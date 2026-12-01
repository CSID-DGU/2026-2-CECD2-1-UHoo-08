"""Compose 모델 비교의 사람 평가 시트를 만들고, 채운 답을 모은다.

    python -m eval.compose_sheet make                                    시트와 답 양식을 만든다
    python -m eval.compose_sheet tally <폴더>/answers_*.csv              채운 답을 모아 표로 낸다
    python -m eval.compose_sheet tally <폴더>/answers_*.csv --out 표.md

시험용 묶음의 추천마다, 모델들이 쓴 이유 문장을 모델 이름을 가리고 나란히 놓는다. 평가자는
추천마다 가장 나은 것을 고르고, 근거 없는 말이 있는 것을 짚는다. 문장은 본 측정 때 저장해 둔
실행 결과(eval/reports/experiments/b_compose/runs)의 첫 실행에서 가져온다. 모델을 부르지 않는다.

모델 이름 대신 A, B, C, D 를 붙인다. 어느 글자가 어느 모델인지는 추천마다 섞는다. 섞는 순서는
묶음 id 와 씨앗 값으로 정해져, 시트를 만들 때와 답을 모을 때 같은 순서가 나온다. 그래서 글자와
모델을 잇는 표를 파일로 두지 않는다. make 와 tally 에는 같은 --models, --seed 를 줘야 한다.

시트에는 사용자가 실제로 보게 될 문장을 싣는다. 모델의 문장이 검증에서 빠진 카드에는 서비스가
대신 내보내는 규칙 문장을 싣는다.

답 양식은 평가자마다 answers_<이름>.csv 로 복사해 채운다. 파일 이름의 <이름> 이 평가자 이름이 된다.
빈 답 양식(answers_template.csv)은 채운 답과 같은 폴더에 있어 answers_*.csv 에 함께 잡힌다. 모을 때는 뺀다.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import random
import sys
from collections import Counter
from pathlib import Path
from typing import Sequence

RUNS_DIR = Path(__file__).resolve().parent / "reports" / "experiments" / "b_compose" / "runs"
OUT_DIR = RUNS_DIR.parent / "human"
# make 가 만드는 빈 답 양식의 파일 이름
TEMPLATE_NAME = "answers_template.csv"

# 시트에 올리는 모델. 본 측정에서 견준 넷이다
MODELS = ("qwen-plus", "claude-haiku-5-5", "gemini-3.5-flash-lite", "claude-sonnet-5-5")
# 글자와 모델을 섞는 씨앗 값. 바꾸면 이미 나눠 준 시트의 답을 모을 수 없다
SEED = 20261130
LABELS = "ABCDEFGH"
# 한 추천에서 시트에 싣는 카드 수. 앞에서부터 싣는다
카드_수 = 5

_경로_이름 = {"S2_SEARCH": "조건 탐색", "S7_REFINE": "조건 수정", "S1_EVALUATE": "상품 평가"}
_답_칸 = ("번호", "묶음", "가장 나은 것", "근거 없는 말이 있는 것")

_안내 = """# Compose 사람 평가 시트

추천 카드에 붙는 이유 문장을 평가한다. 추천마다 문장 묶음이 {모델_수}가지({글자들}) 있다. 묶음마다 다른
모델이 썼고, 어느 글자가 어느 모델인지는 추천마다 다르다.

## 하는 법

1. 추천마다 질문, 조건, 카드(상품 이름, 점수가 높은 항목, 배지)를 본다. 문장을 쓴 모델도 이것만 받았다.
2. 묶음을 세로로 읽는다. 한 묶음이 사용자가 한 화면에서 보게 될 문장들이다.
3. 답 양식(`{답_양식}`)을 `answers_<이름>.csv` 로 복사해 추천마다 두 칸을 채운다.
   - 가장 나은 것: 사용자가 카드에서 읽기에 가장 나은 묶음의 글자 하나. 정말 가릴 수 없을 때만 둘을 쉼표로 적는다
   - 근거 없는 말이 있는 것: 질문, 조건, 카드에 없는 성분, 효과, 후기, 숫자를 말한 문장이 든 묶음의 글자.
     여럿이면 쉼표로 적고, 없으면 비운다
4. 다른 평가자의 답은 보지 않고 채운다.

카드가 여럿인 추천은 앞에서 {카드_수}개만 실었다. 문장은 40자 이내의 한 문장, 해요체여야 한다.
"""


def labels_for(case_id: str, models: Sequence[str] = MODELS, seed: int = SEED) -> dict[str, str]:
    """이 추천에서 글자마다 가리키는 모델. 추천마다 다르게 섞고, 같은 값을 주면 늘 같은 순서다."""
    섞은 = list(models)
    random.Random(f"{seed}:{case_id}").shuffle(섞은)
    return dict(zip(LABELS, 섞은))


def shown_sentences(trial, cards: int = 카드_수) -> list[str]:
    """사용자가 카드에서 보게 될 문장. 모델의 문장이 쓰이지 못한 카드는 규칙 문장이다."""
    from eval.compose_metrics import USED, card_status
    from rules.guard_rules import fallback_reason

    건 = trial.case
    문장들: list[str] = []
    for 카드 in 건["input"]["cards"][:cards]:
        상태, 문장 = card_status(trial, 카드)
        if 상태 != USED:
            점수_항목 = 건["expected"]["evidence"][카드["product_id"]].get("breakdown") or []
            문장 = fallback_reason(점수_항목) or ""
        문장들.append(문장)
    return 문장들


def _칸(글: str) -> str:
    """표의 칸에 넣을 글. 세로줄이 칸을 가르지 않게 한다."""
    return 글.replace("|", "\\|").replace("\n", " ")


def make_sheet(
    cases: Sequence[dict], trials: dict[str, dict], *,
    models: Sequence[str] = MODELS, cards: int = 카드_수, seed: int = SEED,
) -> str:
    """시트 본문. trials 는 {모델: {묶음 id: 그 묶음에 답한 기록}} 이다."""
    줄 = [_안내.format(
        모델_수=len(models), 글자들=", ".join(LABELS[:len(models)]), 카드_수=cards, 답_양식=TEMPLATE_NAME,
    )]
    for 번호, 건 in enumerate(cases, start=1):
        입력 = 건["input"]
        글자 = labels_for(건["id"], models, seed)
        줄 += [f"## {번호}. {(입력.get('query') or {}).get('raw') or '(질문 없음)'}", ""]
        줄.append(f"- 묶음: {건['id']} ({_경로_이름.get(입력['scenario'], 입력['scenario'])})")
        줄.append(f"- 조건: {', '.join(입력['conditions']) or '없음'}")
        if 입력.get("parent_query"):
            줄.append(f"- 이전 질문: {입력['parent_query']}")
        줄 += ["", "| 카드 | 상품 | 점수가 높은 항목 | 배지 |", "| ---: | --- | --- | --- |"]
        for i, 카드 in enumerate(입력["cards"][:cards], start=1):
            항목 = ", ".join(항목["label"] for 항목 in 카드.get("top_items") or [])
            배지 = ", ".join(카드.get("badges") or [])
            줄.append(f"| {i} | {_칸(카드.get('name') or '')} | {항목} | {_칸(배지)} |")

        문장들 = {글: shown_sentences(trials[모델][건["id"]], cards) for 글, 모델 in 글자.items()}
        줄 += ["", "| 카드 | " + " | ".join(글자) + " |", "| ---: | " + " | ".join("---" for _ in 글자) + " |"]
        for i in range(len(입력["cards"][:cards])):
            줄.append(f"| {i + 1} | " + " | ".join(_칸(문장들[글][i]) for 글 in 글자) + " |")
        줄.append("")
    return "\n".join(줄)


def answer_template(cases: Sequence[dict]) -> str:
    """평가자가 채울 답 양식(CSV). 추천마다 한 줄이다."""
    글 = io.StringIO()
    쓰기 = csv.writer(글, lineterminator="\n")
    쓰기.writerow(_답_칸)
    for 번호, 건 in enumerate(cases, start=1):
        쓰기.writerow([번호, 건["id"], "", ""])
    return 글.getvalue()


def _글자들(칸: str | None) -> list[str]:
    """ "a, C" 처럼 적은 칸에서 글자를 뽑는다. 쉼표, 띄어쓰기, 슬래시로 나눈 것을 모두 받는다."""
    return [글 for 글 in (칸 or "").upper().replace("/", ",").replace(" ", ",").split(",") if 글]


def read_answers(path: Path) -> dict[str, dict[str, list[str]]]:
    """채운 답 양식을 읽는다. {묶음 id: {"best": [글자], "unsupported": [글자]}}"""
    # 엑셀이 저장한 파일은 맨 앞에 표시 글자가 붙는다. 있든 없든 읽는다
    with path.open(encoding="utf-8-sig", newline="") as f:
        return {
            줄["묶음"]: {"best": _글자들(줄.get("가장 나은 것")),
                         "unsupported": _글자들(줄.get("근거 없는 말이 있는 것"))}
            for 줄 in csv.DictReader(f) if (줄.get("묶음") or "").strip()
        }


def answer_files(paths: Sequence[str]) -> list[Path]:
    """받은 경로에서 모을 답 파일만 고른다. 빈 답 양식은 평가자의 답이 아니므로 뺀다."""
    return [Path(경로) for 경로 in paths if Path(경로).name != TEMPLATE_NAME]


def tally(
    answers: dict[str, dict[str, dict[str, list[str]]]], *,
    models: Sequence[str] = MODELS, seed: int = SEED,
) -> dict:
    """평가자들의 답을 모델별로 모은다. answers 는 {평가자: read_answers 의 결과} 다.

    가장 나은 것에 글자를 둘 적었으면 표를 반씩 나눈다. 시트에 없는 글자가 있으면 멈춘다.
    """
    표: dict[str, Counter] = {평가자: Counter() for 평가자 in answers}
    짚임: Counter = Counter()
    빈_칸 = 0
    고른_모델: dict[str, list[frozenset[str]]] = {}
    for 평가자, 답들 in answers.items():
        for 묶음, 답 in 답들.items():
            글자 = labels_for(묶음, models, seed)
            모르는 = [글 for 글 in (*답["best"], *답["unsupported"]) if 글 not in 글자]
            if 모르는:
                raise ValueError(f"{평가자} 의 {묶음}: 시트에 없는 글자다 {모르는}")
            for 글 in 답["unsupported"]:
                짚임[글자[글]] += 1
            if not 답["best"]:
                빈_칸 += 1
                continue
            for 글 in 답["best"]:
                표[평가자][글자[글]] += 1 / len(답["best"])
            고른_모델.setdefault(묶음, []).append(frozenset(글자[글] for 글 in 답["best"]))

    모두_답한 = [고른 for 고른 in 고른_모델.values() if len(고른) == len(answers)]
    return {
        "평가자": list(answers),
        "표": {모델: {평가자: 표[평가자][모델] for 평가자 in answers} for 모델 in models},
        "짚임": {모델: 짚임[모델] for 모델 in models},
        "빈_칸": 빈_칸,
        "묶음_수": len({묶음 for 답들 in answers.values() for 묶음 in 답들}),
        "모두_답한_묶음": len(모두_답한),
        # 평가자가 모두 같은 모델 하나를 고른 추천
        "모두_같음": sum(len(set(고른)) == 1 and len(고른[0]) == 1 for 고른 in 모두_답한),
    }


def _수(값: float) -> str:
    return f"{값:g}"


def tally_markdown(결과: dict) -> str:
    """모은 결과를 리포트에 붙일 표로 쓴다."""
    평가자 = 결과["평가자"]
    전체 = sum(sum(표.values()) for 표 in 결과["표"].values())
    줄 = [
        f"## 사람 평가 (평가자 {len(평가자)}명, 추천 {결과['묶음_수']}건)", "",
        "| 모델 | 가장 낫다고 뽑힌 수 | 비율 | 평가자별 | 근거 없는 말이 있다고 짚인 수 |",
        "| --- | ---: | ---: | --- | ---: |",
    ]
    for 모델, 표 in sorted(결과["표"].items(), key=lambda 항목: -sum(항목[1].values())):
        합 = sum(표.values())
        비율 = f"{합 / 전체 * 100:.1f}%" if 전체 else "-"
        줄.append(f"| {모델} | {_수(합)} | {비율} | {', '.join(f'{이름} {_수(표[이름])}' for 이름 in 평가자)} | "
                  f"{결과['짚임'][모델]} |")
    줄 += [
        "",
        f"- 평가자가 모두 같은 모델을 고른 추천: {결과['모두_같음']} / {결과['모두_답한_묶음']}",
        f"- 가장 나은 것을 비워 둔 칸: {결과['빈_칸']}",
        "- 가장 나은 것에 글자를 둘 적은 답은 표를 반씩 나눴다. 근거 없는 말은 평가자 한 명이 한 추천에서 짚은 것을 한 번으로 셌다",
    ]
    return "\n".join(줄)


def _첫_실행(runs_dir: Path, models: Sequence[str], split: str, 묶음: Sequence[dict]) -> dict[str, dict]:
    """모델마다 저장해 둔 실행 결과의 첫 실행을 읽는다. {모델: {묶음 id: 기록}}"""
    from eval.compose_metrics import from_records

    기록들: dict[str, dict] = {}
    for 모델 in models:
        적힌 = json.loads((runs_dir / f"{모델}_{split}.json").read_text(encoding="utf-8"))
        기록들[모델] = {t.case["id"]: t for t in from_records(적힌["runs"], 묶음)[0]}
    return 기록들


def main() -> None:
    from eval.run_compose_eval import read_cases

    ap = argparse.ArgumentParser(description="Compose 사람 평가 시트")
    ap.add_argument("일", choices=["make", "tally"], help="make 는 시트를 만들고, tally 는 채운 답을 모은다")
    ap.add_argument("answers", nargs="*", help="tally: 채운 답 파일들 (answers_<이름>.csv)")
    ap.add_argument("--models", default=",".join(MODELS), help="시트에 올릴 모델. 쉼표로 나눈다")
    ap.add_argument("--seed", type=int, default=SEED, help="글자와 모델을 섞는 씨앗 값")
    ap.add_argument("--split", default="test", choices=["dev", "test"])
    ap.add_argument("--version", default="v1", help="묶음 버전")
    ap.add_argument("--cards", type=int, default=카드_수, help="make: 한 추천에서 싣는 카드 수")
    ap.add_argument("--runs-dir", default=str(RUNS_DIR), help="make: 실행 결과가 있는 폴더")
    ap.add_argument("--out-dir", default=str(OUT_DIR), help="make: 시트와 답 양식을 둘 폴더")
    ap.add_argument("--out", help="tally: 표를 파일로 저장")
    args = ap.parse_args()
    models = [모델 for 모델 in args.models.split(",") if 모델]

    if args.일 == "make":
        전체 = read_cases(None, args.version)
        묶음 = [건 for 건 in 전체 if 건["split"] == args.split]
        기록들 = _첫_실행(Path(args.runs_dir), models, args.split, 전체)
        폴더 = Path(args.out_dir)
        폴더.mkdir(parents=True, exist_ok=True)
        (폴더 / "sheet.md").write_text(
            make_sheet(묶음, 기록들, models=models, cards=args.cards, seed=args.seed), encoding="utf-8")
        # 엑셀에서 한글이 깨지지 않게 맨 앞에 표시 글자를 붙여 저장한다
        (폴더 / TEMPLATE_NAME).write_text(answer_template(묶음), encoding="utf-8-sig")
        print(f"저장: {폴더 / 'sheet.md'}, {폴더 / TEMPLATE_NAME} (추천 {len(묶음)}건)", file=sys.stderr)
        return

    파일들 = answer_files(args.answers)
    if not 파일들:
        ap.error("tally 에는 채운 답 파일을 준다")
    if len(파일들) < len(args.answers):
        print(f"빈 답 양식({TEMPLATE_NAME})은 빼고 모은다", file=sys.stderr)
    answers = {파일.stem.removeprefix("answers_"): read_answers(파일) for 파일 in 파일들}
    본문 = tally_markdown(tally(answers, models=models, seed=args.seed))
    if args.out:
        Path(args.out).write_text(본문 + "\n", encoding="utf-8")
        print(f"저장: {args.out}", file=sys.stderr)
    else:
        print(본문)


if __name__ == "__main__":
    main()
