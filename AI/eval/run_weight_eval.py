"""Weight 평가 묶음으로 점수 가중치 보정 모델을 잰다.

    python -m eval.run_weight_eval --model claude-haiku-5-5 --split dev --runs 1     연습용으로 한 번
    python -m eval.run_weight_eval --model claude-haiku-5-5 --out eval/reports/experiments/b_weight/claude-haiku-5-5_20261202.md
    python -m eval.run_weight_eval --model claude-haiku-5-5 --dump haiku.json        실행 결과를 남긴다
    python -m eval.run_weight_eval --load haiku.json --out ...                       다시 채점만 한다

모델을 고르면 그동안만 Weight 역할에 그 모델을 끼운다. 후보와 부르는 곳은
eval/model_candidates.py 에 있다. 고르지 않으면 지금 설정된 모델로 돈다.

입력 묶음(eval/golden/weight/inputs_v1.jsonl)의 입력마다 검색 목적 다섯 가지를 끼워, 서비스가 쓰는
함수(services.scoring.ask_multipliers)로 그대로 묻는다. 프롬프트와 응답 제한 시간이 서비스와 같다.
받은 배수로 실제 경로 묶음(adjust_v1.jsonl)의 후보 목록을 다시 줄 세운다. DB 와 추천 경로는 쓰지 않는다.

같은 묶음을 여러 번 반복해 평균과 흔들림을 낸다. 측정 항목은 eval/weight_metrics.py 에 있다.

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
from typing import Any, Awaitable, Callable

GOLDEN_DIR = Path(__file__).resolve().parent / "golden" / "weight"

# 건 하나를 받아 그 건의 답(항목 → 배수)을 돌려준다
Ask = Callable[[dict], Awaitable[Any]]


def _읽기(경로: Path) -> list[dict]:
    return [json.loads(줄) for 줄 in 경로.read_text(encoding="utf-8").splitlines() if 줄.strip()]


def read_cases(split: str | None = None, version: str = "v1") -> list[dict]:
    """입력 묶음에 검색 목적을 끼운 건을 읽는다. split 을 주면 그 묶음만 고른다."""
    from eval.weight_metrics import expand

    입력 = [건 for 건 in _읽기(GOLDEN_DIR / f"inputs_{version}.jsonl")
            if split is None or 건.get("split") == split]
    return expand(입력, _읽기(GOLDEN_DIR / f"adjust_{version}.jsonl"))


async def ask_model(건: dict) -> Any:
    """건의 입력을 서비스가 쓰는 함수로 그대로 묻는다. 답을 JSON 으로 읽은 값을 돌려준다."""
    from services.scoring import ask_multipliers

    입력 = 건["input"]
    return await ask_multipliers(
        입력["weights"], 입력["search_purpose"], 입력["conditions"], 입력["value_seeking"],
    )


async def run_model(
    cases: list[dict], runs: int = 1, concurrency: int = 1, ask: Ask = ask_model,
) -> list[list]:
    """묶음을 runs 번 묻는다. 실행마다 Trial 목록 하나를 돌려준다.

    건마다 걸린 시간과 그 사이의 LLM 호출 기록을 함께 남긴다. 한 건이 실패해도 나머지는 묻는다.
    동시에 여러 건을 보내면 빨리 끝나지만 걸린 시간이 실제보다 길게 나올 수 있어, 시간을 재는
    실행은 concurrency 를 1 로 둔다.
    """
    from eval.weight_metrics import Trial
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
    if not args.model:
        return None
    from eval.model_candidates import CANDIDATES

    후보 = CANDIDATES[args.model]
    # 배수의 답은 스키마를 넘기지 않는다. 켜진 항목이 키라 요청마다 모양이 다르다
    return {"이름": 후보.model, "부르는 곳": 후보.place, "모델 설정": 후보.describe(schema=False)}


def _돌리기(args, cases: list[dict]) -> list[list]:
    """묶음을 묻는다. 모델을 골랐으면 그동안만 Weight 의 모델을 그 후보로 바꿔 끼운다."""
    def 돌리기() -> list[list]:
        return asyncio.run(run_model(cases, args.runs, args.concurrency))

    if not args.model:
        return 돌리기()

    from eval.model_candidates import use_candidate
    from services.llm import LLMRole

    with use_candidate(LLMRole.WEIGHT, args.model):
        return 돌리기()


def _문제_글(version: str, runs: list[list]) -> str:
    """리포트 머리말에 적을 문제. 실제로 물은 묶음에서 센다."""
    건들 = [t.case for t in runs[0]]
    split = "/".join(sorted({건["split"] for 건 in 건들}))
    입력 = len({건["input_id"] for 건 in 건들})
    return f"inputs_{version} `{split}` 입력 {입력}건 × 검색 목적 = {len(건들)}건"


def main() -> None:
    from eval.model_candidates import CANDIDATES
    from eval.weight_metrics import from_records, to_markdown, to_records
    from services.scoring import LLM_TIMEOUT_S

    ap = argparse.ArgumentParser(description="Weight 모델 비교 평가")
    ap.add_argument("--model", choices=sorted(CANDIDATES), help="Weight 에 끼울 후보 모델. 비우면 지금 설정된 모델")
    ap.add_argument("--split", default="test", choices=["dev", "test", "all"])
    ap.add_argument("--version", default="v1", help="묶음 버전")
    ap.add_argument("--only", help="이 입력 하나만 묻는다 (예: weight-g-0101). 검색 목적 다섯 가지를 모두 묻는다")
    ap.add_argument("--limit", type=int, help="앞에서 입력 N건만 묻는다")
    ap.add_argument("--runs", type=int, default=5, help="반복 횟수")
    ap.add_argument("--concurrency", type=int, default=1, help="동시에 보낼 건수")
    ap.add_argument("--dump", help="실행 결과를 JSON 으로 저장")
    ap.add_argument("--load", help="저장해 둔 실행 결과를 읽어 다시 채점한다. LLM 을 부르지 않는다")
    ap.add_argument("--out", help="리포트를 파일로 저장")
    args = ap.parse_args()
    if args.limit is not None and args.limit < 1:
        ap.error("--limit 은 1 이상이어야 한다")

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
            cases = [건 for 건 in cases if 건["input_id"] == args.only]
        if args.limit:
            고른 = list(dict.fromkeys(건["input_id"] for 건 in cases))[:args.limit]
            cases = [건 for 건 in cases if 건["input_id"] in 고른]
        if not cases:
            raise SystemExit(f"물을 묶음이 없다: {GOLDEN_DIR} (split={args.split}, only={args.only})")
        runs = _돌리기(args, cases)
        실행_코드, 실행_후보 = 지금_코드, _후보_설정(args)
    if args.dump:
        경로 = Path(args.dump)
        경로.parent.mkdir(parents=True, exist_ok=True)
        경로.write_text(json.dumps(
            {"코드": 실행_코드, "묶음 버전": args.version, "모델 후보": 실행_후보, "runs": to_records(runs)},
            ensure_ascii=False,
        ), encoding="utf-8")
        print(f"실행 결과 저장: {args.dump}", file=sys.stderr)

    모델들 = sorted({c.model for run in runs for t in run for c in t.calls})
    머리말 = {
        "날짜": str(date.today()),
        "문제": _문제_글(args.version, runs),
        "모델": ", ".join(모델들) or "-",
    }
    # 모델마다 부르는 곳과 설정이 달라, 시간과 비용을 읽을 때 함께 봐야 한다.
    # 저장된 결과를 읽었으면 지금 설정이 아니라 실행한 때의 설정을 적는다
    if 실행_후보:
        머리말["부르는 곳"] = 실행_후보["부르는 곳"]
        머리말["모델 설정"] = 실행_후보["모델 설정"]
    머리말["응답 제한 시간"] = f"{LLM_TIMEOUT_S:g}초 (서비스와 같음)"
    # 결과를 낸 프롬프트와 코드는 실행한 때의 커밋이다
    머리말["코드"] = 실행_코드
    if args.load:
        머리말["다시 채점한 코드"] = 지금_코드

    이름 = (실행_후보 or {}).get("이름") or ", ".join(모델들) or "모델 없음"
    본문 = to_markdown(runs=runs, 머리말=머리말, 제목=f"Weight 모델 비교: {이름}")
    if not args.out:
        print(본문)
        return
    경로 = Path(args.out)
    경로.parent.mkdir(parents=True, exist_ok=True)
    경로.write_text(본문 + "\n", encoding="utf-8")
    print(f"저장: {경로}", file=sys.stderr)


if __name__ == "__main__":
    main()
