"""시나리오 골든셋을 실제 추천 경로로 돌려 Weight 평가 묶음을 만든다 → eval/golden/weight/adjust_v1.jsonl

점수 가중치 보정 모델을 견주려면 모든 모델이 같은 입력을 받아야 한다. 추천 경로는 돌릴 때마다
후보와 점수가 조금씩 달라지므로, 한 번 돌려 보정 LLM 에 들어가는 입력과 그때 채점한 후보를 적어
둔다. 모델 비교 평가는 이 파일과 입력 묶음(inputs_v1.jsonl)만 읽고 DB 와 추천 경로를 쓰지 않는다.

합성 사용자로 돌리면 모델 입력이 몇 가지로 몰린다(만든 기록 eval/prompts/weight_adjust_v1.md).
그래서 평가가 모델에 묻는 입력은 입력 묶음에 따로 두고, 이 파일은 그 입력이 가리키는 후보 목록으로 쓴다.

    cd AI
    python -m eval.make_weight_cases                                   전부 만들어 파일로 저장한다
    python -m eval.make_weight_cases --only scenario-g-0004 --out -    한 건만 화면에 낸다
    python -m eval.make_weight_cases --check                           만든 묶음에서 모델 입력이 같은 건을 찾는다

실제 키와 DB 를 쓴다. 합성 사용자가 적재돼 있어야 한다(python -m eval.load_synthetic).
보정 LLM 은 부르지 않고, 물으려던 입력만 받아 적는다. 보정하지 않은 가중치(배수 모두 1.0)로
채점이 이어진다. 검색과 이유 문장 같은 그 밖의 단계는 실제로 돈다.

채점(score)을 거치는 질문 경로의 문제만 쓴다(조건 탐색, 조건 수정, 상품 평가). 문제 하나가
묶음 한 건이 된다. split 과 번호는 원래 문제의 것을 따른다(scenario-g-0004 → weight-g-0004).
채점하지 않았거나 보정할 항목이 없는 문제는 빠진다.

    input.weights, conditions, value_seeking   LLM 에 그대로 보내는 입력
                                               (prompts.weight_adjustment_v2 의 사용자 프롬프트)
    input.search_purpose                       추천 경로가 넘긴 검색 목적. 합성 사용자에게는 없다
    input 의 나머지                             사람이 읽을 맥락. 어느 문제인지, 질의 요약, 추천 기준
    expected.products                          그때 채점한 후보. 상품마다 항목 점수, 검색 유사도,
                                               평점이 있는지. 보정한 가중치로 순위를 다시 매길 때 쓴다

검색 목적은 평가 도구가 바꿔 끼운다. 합성 사용자에게는 목적이 없어, 적힌 값만으로는 목적에 따른
보정을 시험할 수 없다.

가중치는 사용자 선호와 요청 플래그로 정해지므로 문제가 달라도 모델 입력이 같아질 수 있다.
만들고 나면 입력이 같은 건을 알린다.

이미 있는 파일은 덮어쓰지 않는다. 다시 만들면 후보가 달라져 이전 리포트와 견줄 수 없다.
내용을 바꾸려면 새 버전 이름으로 만든다(--out eval/golden/weight/adjust_v2.jsonl).
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Awaitable, Callable, Iterator

OUT = Path(__file__).resolve().parent / "golden" / "weight" / "adjust_v1.jsonl"

# 채점을 거치는 질문 경로
SCENARIOS = ("S2_SEARCH", "S7_REFINE", "S1_EVALUATE")

# 보정 LLM 에 물으려던 입력 하나와 그때 채점한 후보
Ask = dict[str, Any]
# (물으려던 입력들, 경로를 다 돈 상태) 를 돌려준다
OneRun = Callable[[dict], Awaitable[tuple[list[Ask], dict]]]


def select(기록: list[dict]) -> list[dict]:
    """채점을 거치는 질문 경로의 문제만 고른다."""
    return [rec for rec in 기록 if rec["input"]["scenario"] in SCENARIOS]


def case_id(scenario_id: str) -> str:
    """원래 문제의 번호를 그대로 쓴다. scenario-g-0004 → weight-g-0004"""
    return f"weight-g-{scenario_id.rsplit('-', 1)[-1]}"


def _후보(상품들: list[dict], 매긴: list[dict]) -> list[dict]:
    """채점한 후보마다 순위를 다시 매기는 데 필요한 값. 총점 순서를 지킨다.

    점수를 낼 수 없어 빠진 상품은 채점 결과에 없으므로 담지 않는다.
    """
    정보 = {상품["product_id"]: 상품 for 상품 in 상품들}
    return [
        {
            "product_id": 점수["product_id"],
            "similarity": 정보.get(점수["product_id"], {}).get("similarity") or 0.0,
            "rated": 정보.get(점수["product_id"], {}).get("average_score") is not None,
            "scores": {항목["key"]: 항목["score"] for 항목 in 점수["breakdown"]},
        }
        for 점수 in 매긴
    ]


@contextmanager
def capture_weights() -> Iterator[list[Ask]]:
    """이 범위 안에서 보정 LLM 에 물으려던 입력과 그때 채점한 후보를 모은다. LLM 은 부르지 않는다."""
    from services import scoring

    받은: list[Ask] = []
    원래_배수 = scoring._llm_배수
    원래_채점 = scoring.score_products

    async def _llm_배수(가중치: dict[str, float], ctx) -> dict[str, float]:
        spec = ctx.query_spec
        받은.append({
            "job_id": ctx.job_id,
            "weights": dict(가중치),
            "conditions": list(spec.conditions),
            "value_seeking": spec.value_seeking,
            "search_purpose": ctx.user_profile.get("search_purpose"),
            "target": spec.target.value,
            "products": None,
        })
        # 빈 배수를 돌려주면 모든 항목이 1.0, 곧 보정하지 않은 가중치로 채점한다
        return {}

    async def score_products(products, ctx, prior, *, lite):
        앞 = len(받은)
        매긴 = await 원래_채점(products, ctx, prior, lite=lite)
        # 보정을 물은 채점이면 그 입력에 채점 결과를 붙인다. 간단 채점은 보정을 묻지 않는다
        if len(받은) > 앞:
            받은[-1]["products"] = _후보(products, 매긴)
        return 매긴

    scoring._llm_배수 = _llm_배수
    scoring.score_products = score_products
    try:
        yield 받은
    finally:
        scoring._llm_배수 = 원래_배수
        scoring.score_products = 원래_채점


def _이_문제의_입력(받은: list[Ask], job_id: str) -> Ask | None:
    """물으려던 입력 중 이 문제의 것. 켜진 항목이 없으면 서비스도 LLM 을 부르지 않으므로 뺀다.

    조건 수정은 이전 검색도 함께 돌아 입력이 둘 모인다. 이번 job 의 마지막 채점을 고른다.
    이번 검색에 후보가 없어 채점하지 않았으면 이전 검색의 입력을 쓰지 않고 뺀다.
    """
    for 입력 in reversed(받은):
        if 입력["job_id"] == job_id and 입력["products"] is not None:
            return 입력 if any(값 > 0 for 값 in 입력["weights"].values()) else None
    return None


def build_case(rec: dict, 입력: Ask, 상태: dict) -> dict:
    """시나리오 문제 하나와 그 문제를 돌린 상태로 묶음 한 건을 만든다."""
    결과 = 상태.get("result") or {}
    건_입력: dict[str, Any] = {
        "from": rec["id"],
        "scenario": rec["input"]["scenario"],
        "query": 결과.get("query") or {},
        "target": 입력["target"],
        "weights": 입력["weights"],
        "conditions": 입력["conditions"],
        "value_seeking": 입력["value_seeking"],
        "search_purpose": 입력["search_purpose"],
    }
    이전 = (rec["input"].get("parent") or {}).get("raw_query")
    if 이전:
        건_입력["parent_query"] = 이전
    return {
        "id": case_id(rec["id"]), "split": rec["split"], "source": rec["source"],
        "tags": rec.get("tags") or [],
        "input": 건_입력,
        "expected": {"products": 입력["products"]},
        "check": "property",
    }


def model_input(건: dict) -> list:
    """모델에 들어가는 입력. 켜진 항목의 가중치, 조건, 가성비 요청이다. 검색 목적은 평가 도구가 끼운다."""
    입력 = 건["input"]
    켜진 = {키: 값 for 키, 값 in 입력["weights"].items() if 값 > 0}
    return [켜진, 입력["conditions"], 입력["value_seeking"]]


def same_inputs(묶음: list[dict]) -> list[list[dict]]:
    """모델에 들어가는 입력이 같은 건끼리 모은다. 혼자인 건은 내지 않는다."""
    모음: dict[str, list[dict]] = {}
    for 건 in 묶음:
        키 = json.dumps(model_input(건), ensure_ascii=False, sort_keys=True)
        모음.setdefault(키, []).append(건)
    return [건들 for 건들 in 모음.values() if len(건들) > 1]


def same_input_lines(묶음: list[dict]) -> list[str]:
    """입력이 같은 건을 알리는 줄. 시험용과 연습용에 걸친 것을 먼저 적는다."""
    모음 = [(len({건["split"] for 건 in 건들}) > 1, 건들) for 건들 in same_inputs(묶음)]
    줄 = [f"모델 입력(가중치, 조건, 가성비 요청)이 같은 건: {len(모음)}묶음, "
          f"그중 시험용과 연습용에 걸친 것 {sum(걸침 for 걸침, _ in 모음)}묶음"]
    for 걸침, 건들 in sorted(모음, key=lambda 항목: not 항목[0]):
        줄.append(f"  {'시험용과 연습용' if 걸침 else '같은 split'}: "
                  + ", ".join(f"{건['id']}({건['split']})" for 건 in 건들))
    return 줄


async def make(기록: list[dict], 한_건: OneRun) -> dict[str, list]:
    """문제마다 묶음 한 건을 만든다. 한 건이 터져도 나머지는 만든다.

    cases 는 만든 묶음, skipped 는 채점하지 않았거나 보정할 항목이 없어 빠진 문제 id, errors 는 돌리다 터진 문제다.
    """
    묶음: list[dict] = []
    빠진: list[str] = []
    오류: list[dict] = []
    for rec in 기록:
        try:
            받은, 상태 = await 한_건(rec)
        except Exception as e:
            오류.append({"id": rec["id"], "error": repr(e)})
            print(f"  오류 {rec['id']}: {e!r}", file=sys.stderr)
            continue
        입력 = _이_문제의_입력(받은, 상태["job_id"])
        if 입력 is None:
            빠진.append(rec["id"])
            print(f"  빠짐 {rec['id']}: 채점하지 않았거나 보정할 항목이 없다", file=sys.stderr)
            continue
        묶음.append(build_case(rec, 입력, 상태))
        print(f"  {rec['id']} → {묶음[-1]['id']} 후보 {len(입력['products'])}개", file=sys.stderr)
    return {"cases": 묶음, "skipped": 빠진, "errors": 오류}


async def _한_건_실제(rec: dict) -> tuple[list[Ask], dict]:
    from eval.run_scenario_eval import run_record

    with capture_weights() as 받은:
        상태 = await run_record(rec)
    return 받은, 상태


def _줄들(묶음: list[dict]) -> str:
    return "".join(json.dumps(건, ensure_ascii=False) + "\n" for 건 in 묶음)


def main() -> None:
    from eval.run_scenario_eval import read_golden

    ap = argparse.ArgumentParser(description="Weight 평가 묶음 만들기")
    ap.add_argument("--split", default="all", choices=["dev", "test", "all"])
    ap.add_argument("--only", help="이 시나리오 문제 하나만 돌린다")
    ap.add_argument("--limit", type=int, help="앞에서 N건만 돌린다")
    ap.add_argument("--out", default=str(OUT), help="저장할 파일. '-' 면 화면에만 낸다")
    ap.add_argument("--check", nargs="?", const=str(OUT), metavar="파일",
                    help="묶음을 만들지 않고, 이미 만든 묶음에서 모델 입력이 같은 건을 찾는다")
    args = ap.parse_args()

    if args.check:
        줄들 = Path(args.check).read_text(encoding="utf-8").splitlines()
        print("\n".join(same_input_lines([json.loads(줄) for 줄 in 줄들 if 줄.strip()])))
        return

    경로 = None if args.out == "-" else Path(args.out)
    if 경로 is not None and 경로.exists():
        raise SystemExit(f"이미 있는 파일이다: {경로}. 덮어쓰지 않는다. 새 버전 이름으로 만든다")

    기록 = select(read_golden(None if args.split == "all" else args.split, args.only)[0])
    if args.limit:
        기록 = 기록[:args.limit]
    if not 기록:
        raise SystemExit(f"돌릴 문제가 없다 (split={args.split}, only={args.only})")

    만든 = asyncio.run(make(기록, _한_건_실제))
    if 경로 is None:
        print(_줄들(만든["cases"]), end="")
    else:
        경로.parent.mkdir(parents=True, exist_ok=True)
        경로.write_text(_줄들(만든["cases"]), encoding="utf-8")
        print(f"저장: {경로}", file=sys.stderr)
    print(
        f"문제 {len(기록)}건 중 묶음 {len(만든['cases'])}건, "
        f"채점하지 않았거나 보정할 항목 없음 {len(만든['skipped'])}건, 오류 {len(만든['errors'])}건",
        file=sys.stderr,
    )
    print("\n".join(same_input_lines(만든["cases"])), file=sys.stderr)
    # 오류가 난 문제는 묶음에 없다. 모르고 지나가지 않게 실패로 끝낸다
    if 만든["errors"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
