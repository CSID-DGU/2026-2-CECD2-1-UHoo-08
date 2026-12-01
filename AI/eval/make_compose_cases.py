"""시나리오 골든셋을 실제 추천 경로로 돌려 Compose 평가 묶음을 만든다 → eval/golden/compose/reason_v1.jsonl

추천 이유 문장을 쓰는 모델을 견주려면 모든 모델이 같은 입력을 받아야 한다. 추천 경로는
돌릴 때마다 후보와 점수가 조금씩 달라지므로, 한 번 돌려 이유 문장 LLM 에 들어가는 입력을
적어 둔다. 모델 비교 평가는 이 파일만 읽고 DB 와 추천 경로를 쓰지 않는다.

    cd AI
    python -m eval.make_compose_cases                                   전부 만들어 파일로 저장한다
    python -m eval.make_compose_cases --only scenario-g-0004 --out -    한 건만 화면에 낸다
    python -m eval.make_compose_cases --check                           만든 묶음에서 모델 입력이 같은 건을 찾는다

실제 키와 DB 를 쓴다. 합성 사용자가 적재돼 있어야 한다(python -m eval.load_synthetic).
이유 문장 LLM 은 부르지 않고, 물으려던 입력만 받아 적는다. 검색과 점수 보정 같은 그 밖의
단계는 실제로 돈다.

이유 문장 LLM 을 부르는 질문 경로의 문제만 쓴다(조건 탐색, 조건 수정, 상품 평가). 문제 하나가
묶음 한 건이 된다. split 과 번호는 원래 문제의 것을 따른다(scenario-g-0004 → compose-g-0004).
이유를 맡길 카드가 없는 문제는 빠진다.

    input.conditions, input.cards   LLM 에 그대로 보내는 입력 (graph.nodes.compose.ask_reasons)
    input 의 나머지                  사람이 읽을 맥락. 어느 문제인지, 질의 요약, 채점에 쓴 프로필
    expected.evidence               문장이 사실인지 견줄 근거. 카드의 상품마다 점수 항목과 상품 정보

사용자에 따라 달라지지 않는 추천(다른 사람에게 줄 상품, 많이 쓰는 상품)은 문제가 달라도 모델
입력이 같아진다. 만들고 나면 입력이 같은 건을 알린다. 시험용의 건이 연습용의 건과 입력이
같으면 그 건은 연습용과 독립이 아니다.

이미 있는 파일은 덮어쓰지 않는다. 다시 만들면 카드가 달라져 이전 리포트와 견줄 수 없다.
내용을 바꾸려면 새 버전 이름으로 만든다(--out eval/golden/compose/reason_v2.jsonl).
"""
from __future__ import annotations

import argparse
import asyncio
import copy
import json
import sys
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Awaitable, Callable, Iterator

OUT = Path(__file__).resolve().parent / "golden" / "compose" / "reason_v1.jsonl"

# 이유 문장 LLM 을 부르는 질문 경로
SCENARIOS = ("S2_SEARCH", "S7_REFINE", "S1_EVALUATE")

# 근거로 적어 두는 상품 정보
_상품_칸 = (
    "brand", "category", "price", "original_price", "lowest_price",
    "average_score", "review_count", "feature_json", "ingredients",
)

# LLM 에 물으려던 입력 하나. (조건, 카드들)
Ask = tuple[list[str], list[dict]]
# (물으려던 입력들, 경로를 다 돈 상태) 를 돌려준다
OneRun = Callable[[dict], Awaitable[tuple[list[Ask], dict]]]


def select(기록: list[dict]) -> list[dict]:
    """이유 문장 LLM 을 부르는 질문 경로의 문제만 고른다."""
    return [rec for rec in 기록 if rec["input"]["scenario"] in SCENARIOS]


def case_id(scenario_id: str) -> str:
    """원래 문제의 번호를 그대로 쓴다. scenario-g-0004 → compose-g-0004"""
    return f"compose-g-{scenario_id.rsplit('-', 1)[-1]}"


@contextmanager
def capture_asks() -> Iterator[list[Ask]]:
    """이 범위 안에서 이유 문장 LLM 에 물으려던 입력을 모은다. LLM 은 부르지 않는다."""
    from graph.nodes import compose

    받은: list[Ask] = []

    async def ask_reasons(조건: list[str], 카드들: list[dict]) -> dict:
        받은.append((list(조건), copy.deepcopy(카드들)))
        # 빈 답을 돌려주면 Compose 는 모든 카드를 규칙 문장으로 채운다
        return {}

    원래 = compose.ask_reasons
    compose.ask_reasons = ask_reasons
    try:
        yield 받은
    finally:
        compose.ask_reasons = 원래


def _이_문제의_입력(받은: list[Ask], 결과: dict) -> Ask | None:
    """물으려던 입력 중 이 문제의 결과 카드와 상품이 같은 것.

    조건 수정은 이전 검색도 함께 돌아 입력이 둘 모인다. 결과 카드와 견주어 고른다.
    """
    카드_ids = [카드["productId"] for 카드 in 결과.get("items") or [] if 카드.get("breakdown")]
    for 조건, 카드들 in reversed(받은):
        if 카드들 and [카드["product_id"] for 카드 in 카드들] == 카드_ids:
            return 조건, 카드들
    return None


def build_case(rec: dict, 조건: list[str], 카드들: list[dict], 상태: dict) -> dict:
    """시나리오 문제 하나와 그 문제를 돌린 상태로 묶음 한 건을 만든다."""
    결과 = 상태.get("result") or {}
    메타 = 상태.get("product_meta") or {}
    점수표 = {카드["productId"]: 카드.get("breakdown") or [] for 카드 in 결과.get("items") or []}

    근거: dict[str, dict] = {}
    for 카드 in 카드들:
        pid = 카드["product_id"]
        정보 = 메타.get(pid) or {}
        근거[pid] = {**{칸: 정보.get(칸) for 칸 in _상품_칸}, "breakdown": 점수표.get(pid, [])}

    입력: dict[str, Any] = {
        "from": rec["id"],
        "scenario": rec["input"]["scenario"],
        "query": 결과.get("query") or {},
        "user_profile": 상태.get("user_profile") or {},
        "conditions": 조건,
        "cards": 카드들,
    }
    이전 = (rec["input"].get("parent") or {}).get("raw_query")
    if 이전:
        입력["parent_query"] = 이전
    return {
        "id": case_id(rec["id"]), "split": rec["split"], "source": rec["source"],
        "tags": rec.get("tags") or [],
        "input": 입력,
        "expected": {"evidence": 근거},
        "check": "property",
    }


def same_inputs(묶음: list[dict]) -> list[list[dict]]:
    """모델에 들어가는 입력(조건, 카드)이 글자까지 같은 건끼리 모은다. 혼자인 건은 내지 않는다."""
    모음: dict[str, list[dict]] = {}
    for 건 in 묶음:
        키 = json.dumps([건["input"]["conditions"], 건["input"]["cards"]], ensure_ascii=False, sort_keys=True)
        모음.setdefault(키, []).append(건)
    return [건들 for 건들 in 모음.values() if len(건들) > 1]


def same_input_lines(묶음: list[dict]) -> list[str]:
    """입력이 같은 건을 알리는 줄. 시험용과 연습용에 걸친 것을 먼저 적는다."""
    모음 = [(len({건["split"] for 건 in 건들}) > 1, 건들) for 건들 in same_inputs(묶음)]
    줄 = [f"모델 입력(조건, 카드)이 같은 건: {len(모음)}묶음, "
          f"그중 시험용과 연습용에 걸친 것 {sum(걸침 for 걸침, _ in 모음)}묶음"]
    for 걸침, 건들 in sorted(모음, key=lambda 항목: not 항목[0]):
        줄.append(f"  {'시험용과 연습용' if 걸침 else '같은 split'}: "
                  + ", ".join(f"{건['id']}({건['split']})" for 건 in 건들))
    return 줄


async def make(기록: list[dict], 한_건: OneRun) -> dict[str, list]:
    """문제마다 묶음 한 건을 만든다. 한 건이 터져도 나머지는 만든다.

    cases 는 만든 묶음, skipped 는 이유를 맡길 카드가 없어 빠진 문제 id, errors 는 돌리다 터진 문제다.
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
        입력 = _이_문제의_입력(받은, 상태.get("result") or {})
        if 입력 is None:
            빠진.append(rec["id"])
            print(f"  빠짐 {rec['id']}: 이유를 맡길 카드가 없다", file=sys.stderr)
            continue
        묶음.append(build_case(rec, *입력, 상태))
        print(f"  {rec['id']} → {묶음[-1]['id']} 카드 {len(입력[1])}개", file=sys.stderr)
    return {"cases": 묶음, "skipped": 빠진, "errors": 오류}


async def _한_건_실제(rec: dict) -> tuple[list[Ask], dict]:
    from eval.run_scenario_eval import run_record

    with capture_asks() as 받은:
        상태 = await run_record(rec)
    return 받은, 상태


def _줄들(묶음: list[dict]) -> str:
    return "".join(json.dumps(건, ensure_ascii=False) + "\n" for 건 in 묶음)


def main() -> None:
    from eval.run_scenario_eval import read_golden

    ap = argparse.ArgumentParser(description="Compose 평가 묶음 만들기")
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
        f"카드 없음 {len(만든['skipped'])}건, 오류 {len(만든['errors'])}건",
        file=sys.stderr,
    )
    print("\n".join(same_input_lines(만든["cases"])), file=sys.stderr)
    # 오류가 난 문제는 묶음에 없다. 모르고 지나가지 않게 실패로 끝낸다
    if 만든["errors"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
