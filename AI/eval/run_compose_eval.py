"""Compose 평가 묶음으로 추천 이유 문장을 쓰는 모델을 잰다.

    python -m eval.run_compose_eval --model claude-haiku-5-5 --split dev --runs 1     연습용으로 한 번
    python -m eval.run_compose_eval --model claude-haiku-5-5 --out eval/reports/experiments/b_compose/claude-haiku-5-5_20261130.md
    python -m eval.run_compose_eval --model claude-haiku-5-5 --dump haiku.json        실행 결과를 남긴다
    python -m eval.run_compose_eval --load haiku.json --out ...                       다시 채점만 한다
    python -m eval.run_compose_eval --rule --runs 1                                   LLM 없이 규칙 문장으로 잰다

모델을 고르면 그동안만 Compose 역할에 그 모델을 끼운다. 후보와 부르는 곳은
eval/model_candidates.py 에 있다. 고르지 않으면 지금 설정된 모델로 돈다.

--rule 은 LLM 을 부르지 않고 규칙 문장(점수가 높은 두 항목으로 만든 문장)을 답으로 넣는다.
LLM 문장이 쓰이지 못할 때 카드에 나가는 문장이라, 모델을 쓰는 값어치를 견줄 기준선이 된다.

묶음(eval/golden/compose)에 적어 둔 입력을 서비스가 쓰는 함수(graph.nodes.compose.ask_reasons)로
그대로 묻는다. 프롬프트와 응답 제한 시간이 서비스와 같다. DB 와 추천 경로는 쓰지 않는다.

같은 묶음을 여러 번 반복해 평균과 흩어진 정도를 낸다. 측정 항목은 eval/compose_metrics.py 에 있다.

수치는 test 로 낸다. 측정 규칙은 dev 를 보고만 고친다. 실행 결과를 남겨 두면, 규칙을 고친 뒤
모델을 다시 부르지 않고 채점만 다시 할 수 있다.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import subprocess
import sys
import time
from datetime import date
from pathlib import Path
from typing import Any, Awaitable, Callable, Optional

GOLDEN_DIR = Path(__file__).resolve().parent / "golden" / "compose"

# 묶음 한 건을 받아 그 건의 답(상품 id → 문장)을 돌려준다
Ask = Callable[[dict], Awaitable[Any]]

# 규칙 문장으로 잰 결과에 붙이는 이름
RULE = "규칙 문장 (LLM 없음)"


def read_cases(split: str | None = None, version: str = "v1") -> list[dict]:
    """평가 묶음을 읽는다. split 을 주면 그 묶음만 고른다."""
    경로 = GOLDEN_DIR / f"reason_{version}.jsonl"
    묶음 = [json.loads(줄) for 줄 in 경로.read_text(encoding="utf-8").splitlines() if 줄.strip()]
    return [건 for 건 in 묶음 if split is None or 건.get("split") == split]


async def ask_model(건: dict) -> Any:
    """묶음의 입력을 서비스가 쓰는 함수로 그대로 묻는다. 답을 JSON 으로 읽은 값을 돌려준다."""
    from graph.nodes.compose import ask_reasons

    return await ask_reasons(건["input"]["conditions"], 건["input"]["cards"])


async def ask_rule(건: dict) -> dict[str, Optional[str]]:
    """LLM 을 부르지 않고 서비스의 규칙 문장을 답으로 낸다."""
    from rules.guard_rules import fallback_reason

    근거 = 건["expected"]["evidence"]
    return {
        카드["product_id"]: fallback_reason(근거[카드["product_id"]].get("breakdown") or [])
        for 카드 in 건["input"]["cards"]
    }


async def run_model(
    cases: list[dict], runs: int = 1, concurrency: int = 1, ask: Ask = ask_model,
) -> list[list]:
    """묶음을 runs 번 묻는다. 실행마다 Trial 목록 하나를 돌려준다.

    건마다 걸린 시간과 그 사이의 LLM 호출 기록을 함께 남긴다. 한 건이 실패해도 나머지는 묻는다.
    동시에 여러 건을 보내면 빨리 끝나지만 걸린 시간이 실제보다 길게 나올 수 있어, 시간을 재는
    실행은 concurrency 를 1 로 둔다.
    """
    from eval.compose_metrics import Trial
    from services.llm.usage import collect_calls

    문 = asyncio.Semaphore(max(1, concurrency))

    async def 한_건(건: dict):
        async with 문:
            with collect_calls() as 호출:
                시작 = time.perf_counter()
                try:
                    답 = await ask(건)
                except Exception as e:
                    return Trial(case=건, seconds=time.perf_counter() - 시작,
                                 calls=list(호출), error=repr(e))
                return Trial(case=건, answer=답, seconds=time.perf_counter() - 시작, calls=list(호출))

    모든_실행: list[list] = []
    for 번 in range(runs):
        모든_실행.append(list(await asyncio.gather(*(한_건(건) for 건 in cases))))
        실패 = sum(bool(t.error) for t in 모든_실행[-1])
        print(f"  실행 {번 + 1}/{runs} 끝. {len(cases)}건 중 호출 실패 {실패}건", file=sys.stderr)
    return 모든_실행


def _코드_버전() -> str:
    """리포트에 적을 커밋. 프롬프트 버전을 따로 매기지 않으므로 커밋으로 가리킨다."""
    try:
        return subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            capture_output=True, text=True, check=True, cwd=Path(__file__).parent,
        ).stdout.strip()
    except Exception:
        return "알 수 없음"


def _후보_설정(args) -> dict[str, str] | None:
    """저장 파일과 리포트에 적을 모델 후보의 설정. 모델을 고르지 않았으면 None."""
    if args.rule:
        return {"이름": RULE, "부르는 곳": "LLM 을 부르지 않음",
                "모델 설정": "점수가 높은 두 항목의 이름으로 만든 문장"}
    if not args.model:
        return None
    from eval.model_candidates import CANDIDATES

    후보 = CANDIDATES[args.model]
    # 이유 문장은 답의 스키마를 넘기지 않는다. 상품 id 가 키라 요청마다 모양이 다르다
    return {"이름": 후보.model, "부르는 곳": 후보.place, "모델 설정": 후보.describe(schema=False)}


def _돌리기(args, cases: list[dict]) -> list[list]:
    """묶음을 묻는다. 모델을 골랐으면 그동안만 Compose 의 모델을 그 후보로 바꿔 끼운다."""
    def 돌리기(ask: Ask = ask_model) -> list[list]:
        return asyncio.run(run_model(cases, args.runs, args.concurrency, ask))

    if args.rule:
        return 돌리기(ask_rule)
    if not args.model:
        return 돌리기()

    from eval.model_candidates import use_candidate
    from services.llm import LLMRole

    with use_candidate(LLMRole.COMPOSE, args.model):
        return 돌리기()


def _문제_글(version: str, runs: list[list]) -> str:
    """리포트 머리말에 적을 문제. 실제로 물은 묶음에서 센다."""
    건들 = [t.case for t in runs[0]]
    split = "/".join(sorted({건["split"] for 건 in 건들}))
    카드 = sum(len(건["input"]["cards"]) for 건 in 건들)
    return f"reason_{version} `{split}` {len(건들)}건, 카드 {카드}개"


def main() -> None:
    from eval.compose_metrics import from_records, ingredient_groups, to_markdown, to_records
    from eval.model_candidates import CANDIDATES
    from graph.nodes.compose import 이유_LLM_제한_초

    ap = argparse.ArgumentParser(description="Compose 모델 비교 평가")
    ap.add_argument("--model", choices=sorted(CANDIDATES), help="Compose 에 끼울 후보 모델. 비우면 지금 설정된 모델")
    ap.add_argument("--rule", action="store_true", help="LLM 을 부르지 않고 규칙 문장으로 잰다 (기준선)")
    ap.add_argument("--split", default="test", choices=["dev", "test", "all"])
    ap.add_argument("--version", default="v1", help="묶음 버전")
    ap.add_argument("--only", help="이 묶음 한 건만 묻는다")
    ap.add_argument("--limit", type=int, help="앞에서 N건만 묻는다")
    ap.add_argument("--runs", type=int, default=3, help="반복 횟수")
    ap.add_argument("--concurrency", type=int, default=1, help="동시에 보낼 건수")
    ap.add_argument("--dump", help="실행 결과를 JSON 으로 저장")
    ap.add_argument("--load", help="저장해 둔 실행 결과를 읽어 다시 채점한다. LLM 을 부르지 않는다")
    ap.add_argument("--out", help="리포트를 파일로 저장")
    args = ap.parse_args()
    if args.rule and args.model:
        ap.error("--rule 은 모델을 부르지 않는다. --model 과 함께 쓰지 않는다")

    지금_코드 = _코드_버전()
    적힌 = json.loads(Path(args.load).read_text(encoding="utf-8")) if args.load else None
    if 적힌 is not None:
        # 저장할 때의 묶음으로 다시 채점한다
        args.version = 적힌.get("묶음 버전") or args.version
    전체 = read_cases(None, args.version)
    if 적힌 is not None:
        runs = from_records(적힌["runs"], 전체)
        실행_코드, 실행_후보 = 적힌.get("코드") or "알 수 없음", 적힌.get("모델 후보")
        # 다시 채점할 때는 모델을 부르지 않는다. 다른 모델의 결과에 그 모델 이름을 붙이면 안 된다
        저장된_모델 = (실행_후보 or {}).get("이름")
        if args.model and 저장된_모델 != args.model:
            raise SystemExit(
                f"저장된 결과의 모델({저장된_모델 or '고르지 않음'})이 --model {args.model} 과 다르다")
    else:
        cases = [건 for 건 in 전체 if args.split == "all" or 건["split"] == args.split]
        if args.only:
            cases = [건 for 건 in cases if 건["id"] == args.only]
        if args.limit:
            cases = cases[:args.limit]
        if not cases:
            raise SystemExit(f"물을 묶음이 없다: {GOLDEN_DIR} (split={args.split}, only={args.only})")
        runs = _돌리기(args, cases)
        실행_코드, 실행_후보 = 지금_코드, _후보_설정(args)
    if args.dump:
        Path(args.dump).write_text(json.dumps(
            {"코드": 실행_코드, "묶음 버전": args.version, "모델 후보": 실행_후보, "runs": to_records(runs)},
            ensure_ascii=False,
        ), encoding="utf-8")
        print(f"실행 결과 저장: {args.dump}", file=sys.stderr)

    모델들 = sorted({c.model for run in runs for t in run for c in t.calls})
    머리말 = {
        "날짜": str(date.today()),
        "문제": _문제_글(args.version, runs),
        "모델": ", ".join(모델들) or "LLM 을 부르지 않음",
    }
    # 모델마다 부르는 곳과 설정이 달라, 시간과 비용을 읽을 때 함께 봐야 한다.
    # 저장된 결과를 읽었으면 지금 설정이 아니라 실행한 때의 설정을 적는다
    if 실행_후보:
        머리말["부르는 곳"] = 실행_후보["부르는 곳"]
        머리말["모델 설정"] = 실행_후보["모델 설정"]
    if (실행_후보 or {}).get("이름") != RULE:
        머리말["응답 제한 시간"] = f"{이유_LLM_제한_초:g}초 (서비스와 같음)"
    # 결과를 낸 프롬프트와 코드는 실행한 때의 커밋이다
    머리말["코드"] = 실행_코드
    if args.load:
        머리말["다시 채점한 코드"] = 지금_코드

    이름 = (실행_후보 or {}).get("이름") or ", ".join(모델들) or "모델 없음"
    본문 = to_markdown(
        # 성분 이름은 묻지 않은 묶음의 것까지 모아 찾는다. 연습용과 시험용이 같은 규칙으로 채점된다
        runs=runs, groups=ingredient_groups(전체), 머리말=머리말, 제목=f"Compose 모델 비교: {이름}",
    )
    if not args.out:
        print(본문)
        return
    경로 = Path(args.out)
    경로.parent.mkdir(parents=True, exist_ok=True)
    경로.write_text(본문 + "\n", encoding="utf-8")
    print(f"저장: {경로}", file=sys.stderr)


if __name__ == "__main__":
    main()
