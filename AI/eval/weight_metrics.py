"""Weight 모델 비교의 측정 항목.

모델이 입력 하나(eval/golden/weight/inputs_v1.jsonl 의 한 건에 검색 목적을 끼운 것)에 내놓은
배수를 받아, 형식을 지켰는지, 프롬프트의 판단 기준을 지켰는지, 같은 입력을 반복했을 때 얼마나
흔들리는지, 시간과 비용이 얼마인지를 계산한다. LLM 을 부르지 않으므로 키 없이 테스트할 수 있다.

답은 서비스와 같은 순서로 가른다.

    호출 실패   응답을 받지 못했다. 제한 시간을 넘긴 것도 여기에 든다
    양식 어김   답이 JSON 객체가 아니다
    그 밖       항목마다 배수를 본다. 숫자가 아니거나 0.5~2.0 밖이면 그 항목은 1.0 이 된다
                (services.weight_validator.validate_multipliers). 켜지지 않은 항목은 버린다

판단 기준은 프롬프트(prompts/weight_adjustment_v2.py)에 적힌 것만 쓴다. 쓰인 배수(검증을 거친 값)로 본다.

    검색 목적 GIFT      후기 ↑, 내 피부 적합 ↓
    검색 목적 DAILY     내 피부 적합 ↑
    검색 목적 TRAVEL    예산 적합 ↑, 가격 대비 가치 ↑
    검색 목적 SPECIAL   후기 ↑, 내 피부 적합 ↑
    후기를 찾는 조건    후기 ↑ (입력 묶음의 expected.review_request)

↑ 는 배수가 1.0 보다 큰 것, ↓ 는 작은 것이다. 꺼진 항목에 걸린 기준은 세지 않는다(인기 기준의 내 피부 적합).
기준이 걸리지 않은 항목은 1.0 이어야 한다고 보지 않는다. 프롬프트가 든 예 밖에도 이유가 있을 수 있어서,
그런 항목을 바꾼 비율은 따로 센다. 목적이 없고 후기를 찾는 조건도 없으면 프롬프트에 적힌 이유가 없는
입력이라, 그 입력에서 모든 항목을 1.0 으로 둔 비율도 따로 센다. 이 두 비율은 배수를 읽은 답만 센다.
호출이 실패해 모두 1.0 이 된 것을 모델이 그대로 둔 것으로 세지 않기 위해서다.

형식을 못 지킨 답은 셋으로 나눠 센다. 켜진 항목이 빠진 답, 값이 숫자가 아니거나 범위 밖인 답, 켜지지 않은
항목을 적은 답이다. 서비스는 빠진 항목을 1.0 으로 보므로, 바꿀 이유가 없는 항목만 뺀 답은 결과가 같다.

흔들림은 같은 입력에 여러 번 물은 답으로 본다. 쓰인 배수를 곱한 가중치를 켜진 항목끼리 합이 1 이 되게
나눈 값(비중)이 실행마다 얼마나 다른지와, 그 가중치로 입력이 가리키는 후보 목록을 다시 줄 세웠을 때
상위 5개가 실행마다 같은지를 센다. 줄 세우는 방법은 서비스(services.scoring)와 같다.
순위를 보는 항목은 후보가 둘 이상인 건만 센다. 상품 평가는 후보가 하나라 배수가 달라도 순위가 같다.
"""
from __future__ import annotations

import statistics
from collections import Counter
from dataclasses import dataclass, field
from typing import Any, Optional, Sequence

from eval.router_metrics import cost_per_1000, mean_and_spread, percentile
from services.weight_validator import validate_multipliers, 배수_최대, 배수_최소

# 평가 도구가 입력마다 끼우는 검색 목적. BE 가 보내는 네 가지와 없음이다
PURPOSES: tuple[Optional[str], ...] = (None, "DAILY", "GIFT", "TRAVEL", "SPECIAL")

UP, DOWN = "↑", "↓"

# 프롬프트의 판단 기준. 검색 목적마다 올리고 내릴 항목
PURPOSE_RULES: dict[str, dict[str, str]] = {
    "GIFT": {"review": UP, "personalization": DOWN},
    "DAILY": {"personalization": UP},
    "TRAVEL": {"budget_fit": UP, "price_value": UP},
    "SPECIAL": {"review": UP, "personalization": UP},
}
REVIEW_RULE = {"review": UP}

# 답 하나가 어떻게 됐는가
FAILED = "호출 실패"
BAD_FORMAT = "양식 어김"

# 상위 몇 개를 보는가
TOP_K = 5


def purpose_name(목적: Optional[str]) -> str:
    return 목적 or "없음"


def expand(inputs: Sequence[dict], candidates: Sequence[dict]) -> list[dict]:
    """입력마다 검색 목적을 바꿔 끼운 건을 만든다. 건 하나가 모델에 한 번 묻는 프롬프트다.

    candidates 는 실제 경로 묶음(adjust_v1)이다. 입력이 가리키는 후보 목록을 건에 붙인다.
    """
    후보 = {건["id"]: 건["expected"]["products"] for 건 in candidates}
    return [
        {
            "id": f"{입력['id']}/{purpose_name(목적)}",
            "input_id": 입력["id"],
            "split": 입력["split"],
            "tags": 입력.get("tags") or [],
            "input": {**입력["input"], "search_purpose": 목적},
            "expected": 입력["expected"],
            "products": 후보[입력["input"]["base"]],
        }
        for 입력 in inputs
        for 목적 in PURPOSES
    ]


def active_keys(건: dict) -> list[str]:
    """켜진 항목. 서비스가 모델에 보여 주는 항목이다."""
    return [키 for 키, 값 in 건["input"]["weights"].items() if 값 > 0]


def expected_directions(건: dict) -> dict[str, str]:
    """이 건에서 판단 기준이 정한 항목별 방향. 꺼진 항목은 뺀다."""
    방향: dict[str, str] = {}
    if 건["expected"].get("review_request"):
        방향.update(REVIEW_RULE)
    방향.update(PURPOSE_RULES.get(건["input"]["search_purpose"] or "", {}))
    켜진 = set(active_keys(건))
    return {키: 값 for 키, 값 in 방향.items() if 키 in 켜진}


@dataclass
class Trial:
    """건 하나에 모델이 한 번 답한 기록."""

    case: dict
    answer: Any = None                          # 답을 JSON 으로 읽은 값. 읽지 못했거나 호출이 실패하면 None
    seconds: float = 0.0
    calls: list = field(default_factory=list)   # 그동안의 LLM 호출 기록
    error: str = ""


@dataclass(frozen=True)
class Judged:
    """답 하나를 가른 결과."""

    case_id: str
    status: str                       # 호출 실패, 양식 어김, 또는 빈 값(배수를 읽었다)
    multipliers: dict[str, float]     # 쓰인 배수. 켜진 항목마다 하나
    missing_keys: tuple[str, ...]     # 켜진 항목인데 답에 없어 1.0 이 된 것
    bad_keys: tuple[str, ...]         # 값이 숫자가 아니거나 범위 밖이라 1.0 이 된 항목
    extra_keys: tuple[str, ...]       # 켜지지 않은 항목인데 답에 적은 것
    checks: dict[str, bool]           # 판단 기준이 걸린 항목마다 지켰는가
    unruled_changed: tuple[str, ...]  # 기준이 걸리지 않았는데 1.0 에서 벗어난 항목


def _맞는_배수(값: Any) -> bool:
    return isinstance(값, (int, float)) and not isinstance(값, bool) and 배수_최소 <= 값 <= 배수_최대


def judge(t: Trial) -> Judged:
    건 = t.case
    켜진 = active_keys(건)
    if t.error:
        상태 = FAILED
    elif not isinstance(t.answer, dict):
        상태 = BAD_FORMAT
    else:
        상태 = ""
    답 = t.answer if isinstance(t.answer, dict) else {}
    배수 = validate_multipliers(답, 켜진)
    방향 = expected_directions(건)
    지킴 = {키: (배수[키] > 1.0 if 쪽 == UP else 배수[키] < 1.0) for 키, 쪽 in 방향.items()}
    return Judged(
        case_id=건["id"],
        status=상태,
        multipliers=배수,
        missing_keys=tuple(키 for 키 in 켜진 if 상태 == "" and 키 not in 답),
        bad_keys=tuple(키 for 키 in 켜진 if 키 in 답 and not _맞는_배수(답[키])),
        extra_keys=tuple(키 for 키 in 답 if 키 not in 켜진),
        checks=지킴,
        unruled_changed=tuple(키 for 키 in 켜진 if 키 not in 방향 and 배수[키] != 1.0),
    )


def well_formed(판정: Judged) -> bool:
    """답 전체가 형식을 지켰는가. JSON 객체이고, 켜진 항목마다 범위 안의 배수가 있고, 다른 항목이 없다."""
    return 판정.status == "" and not (판정.missing_keys or 판정.bad_keys or 판정.extra_keys)


def no_reason(건: dict) -> bool:
    """바꿀 이유가 없는 건. 검색 목적이 없고 후기를 찾는 조건도 없다."""
    return 건["input"]["search_purpose"] is None and not 건["expected"].get("review_request")


def rankable(건: dict) -> bool:
    """순위가 달라질 수 있는 건. 후보가 둘 이상이다."""
    return len(건["products"]) > 1


# ── 순위 ─────────────────────────────────────────────────────────

def final_weights(건: dict, 배수: dict[str, float]) -> dict[str, float]:
    """쓰인 배수를 곱한 가중치. 서비스의 보정(services.scoring._보정)과 같다."""
    return {키: 값 * 배수.get(키, 1.0) for 키, 값 in 건["input"]["weights"].items()}


def shares(가중치: dict[str, float]) -> dict[str, float]:
    """켜진 항목끼리 합이 1 이 되게 나눈 비중."""
    켜진 = {키: 값 for 키, 값 in 가중치.items() if 값 > 0}
    합 = sum(켜진.values())
    return {키: 값 / 합 for 키, 값 in 켜진.items()} if 합 else {}


def rank(건: dict, 가중치: dict[str, float], k: int = TOP_K) -> list[str]:
    """후보 목록을 이 가중치로 다시 줄 세운 상위 k개. 서비스(services.scoring)와 같은 방법이다.

    항목마다 점수가 있고 가중치가 있는 것만 섞어 가중치 합으로 나누고 반올림한다. 총점이 같으면
    검색 유사도 순이다. 인기 기준이면 평점이 없는 상품을 뒤로 보낸다.
    """
    매긴: list[tuple[str, int, float]] = []
    for 상품 in 건["products"]:
        쓸 = {키: 점수 for 키, 점수 in 상품["scores"].items()
              if 점수 is not None and 가중치.get(키, 0) > 0}
        합 = sum(가중치[키] for 키 in 쓸)
        if 합 <= 0:
            continue
        총점 = round(sum(점수 * 가중치[키] for 키, 점수 in 쓸.items()) / 합)
        매긴.append((상품["product_id"], 총점, 상품.get("similarity") or 0.0))
    매긴.sort(key=lambda 쌍: (쌍[1], 쌍[2]), reverse=True)
    if 건["input"]["target"] == "POPULAR":
        평점_없음 = {상품["product_id"] for 상품 in 건["products"] if not 상품.get("rated")}
        매긴.sort(key=lambda 쌍: 쌍[0] in 평점_없음)
    return [pid for pid, _, _ in 매긴[:k]]


# ── 실행 하나의 측정값 ───────────────────────────────────────────

def _비율(맞음: int, 전체: int) -> Optional[float]:
    return 맞음 / 전체 if 전체 else None


def _순위_바뀜(판정들: Sequence[tuple[Trial, Judged]]) -> list[bool]:
    """보정한 가중치로 줄 세운 상위 5개가 보정 전과 다른가. 순위가 달라질 수 있는 건만 본다."""
    return [
        rank(t.case, final_weights(t.case, 판정.multipliers)) != rank(t.case, t.case["input"]["weights"])
        for t, 판정 in 판정들 if rankable(t.case)
    ]


def _규칙_밖_바뀜(판정들: Sequence[tuple[Trial, Judged]]) -> list[bool]:
    """기준이 걸리지 않은 항목마다 바꿨는가. 배수를 읽은 답만 본다."""
    return [키 in 판정.unruled_changed for t, 판정 in 판정들 if 판정.status == ""
            for 키 in active_keys(t.case) if 키 not in 판정.checks]


def summarize_run(trials: Sequence[Trial]) -> dict[str, Optional[float]]:
    """한 번 실행한 결과의 측정값."""
    판정들 = [(t, judge(t)) for t in trials]
    답한 = [(t, 판정) for t, 판정 in 판정들 if 판정.status == ""]
    기준 = [지킴 for _, 판정 in 판정들 for 지킴 in 판정.checks.values()]
    기준_건 = [판정 for _, 판정 in 판정들 if 판정.checks]
    규칙_밖 = _규칙_밖_바뀜(판정들)
    이유_없음 = [판정 for t, 판정 in 답한 if no_reason(t.case)]
    시간 = [t.seconds for t in trials]
    호출 = [c for t in trials for c in t.calls]
    순위_바뀜 = _순위_바뀜(판정들)
    return {
        "형식을 지킨 답 비율": _비율(sum(well_formed(판정) for _, 판정 in 판정들), len(판정들)),
        "호출이 실패한 비율": _비율(sum(판정.status == FAILED for _, 판정 in 판정들), len(판정들)),
        "답이 JSON 객체가 아닌 비율": _비율(sum(판정.status == BAD_FORMAT for _, 판정 in 판정들), len(판정들)),
        "켜진 항목이 빠진 답 비율": _비율(sum(bool(판정.missing_keys) for _, 판정 in 답한), len(답한)),
        "값이 숫자가 아니거나 범위 밖인 답 비율": _비율(sum(bool(판정.bad_keys) for _, 판정 in 답한), len(답한)),
        "켜지지 않은 항목을 적은 답 비율": _비율(sum(bool(판정.extra_keys) for _, 판정 in 답한), len(답한)),
        "판단 기준을 지킨 비율": _비율(sum(기준), len(기준)),
        "판단 기준을 모두 지킨 건 비율": _비율(sum(all(판정.checks.values()) for 판정 in 기준_건), len(기준_건)),
        "기준이 없는 항목을 바꾼 비율": _비율(sum(규칙_밖), len(규칙_밖)),
        "바꿀 이유가 없는 건을 그대로 둔 비율": _비율(
            sum(all(값 == 1.0 for 값 in 판정.multipliers.values()) for 판정 in 이유_없음), len(이유_없음)),
        "보정 전과 상위 5개가 달라진 비율": _비율(sum(순위_바뀜), len(순위_바뀜)),
        "걸린 시간 가운데 값(초)": percentile(시간, 50),
        "걸린 시간 느린 쪽 값(초)": percentile(시간, 95),
        "호출당 입력 토큰": sum(c.input_tokens for c in 호출) / len(호출) if 호출 else None,
        "호출당 출력 토큰": sum(c.output_tokens for c in 호출) / len(호출) if 호출 else None,
        "추천 1,000건당 비용(달러)": cost_per_1000(trials),
    }


_퍼센트가_아닌_항목 = {
    "걸린 시간 가운데 값(초)", "걸린 시간 느린 쪽 값(초)",
    "호출당 입력 토큰", "호출당 출력 토큰", "추천 1,000건당 비용(달러)",
}


# ── 반복의 흔들림 ────────────────────────────────────────────────

def _건별(runs: Sequence[Sequence[Trial]]) -> dict[str, list[Trial]]:
    건별: dict[str, list[Trial]] = {}
    for run in runs:
        for t in run:
            건별.setdefault(t.case["id"], []).append(t)
    return 건별


def share_spread(runs: Sequence[Sequence[Trial]]) -> Optional[float]:
    """같은 건의 비중이 실행마다 다른 정도. 건마다 항목별 표준편차를 내어 모두 평균한다(비중의 %p)."""
    if len(runs) < 2:
        return None
    편차들: list[float] = []
    for 시도들 in _건별(runs).values():
        if len(시도들) < 2:
            continue
        비중들 = [shares(final_weights(t.case, judge(t).multipliers)) for t in 시도들]
        for 키 in 비중들[0]:
            편차들.append(statistics.pstdev(비중[키] for 비중 in 비중들))
    return statistics.fmean(편차들) if 편차들 else None


def top_agreement(runs: Sequence[Sequence[Trial]], k: int = TOP_K) -> Optional[float]:
    """같은 건을 여러 번 물었을 때 다시 줄 세운 상위 k개가 모든 실행에서 순서까지 같았던 비율."""
    if len(runs) < 2:
        return None
    같음 = []
    for 시도들 in _건별(runs).values():
        if len(시도들) < 2 or not rankable(시도들[0].case):
            continue
        순위들 = {tuple(rank(t.case, final_weights(t.case, judge(t).multipliers), k)) for t in 시도들}
        같음.append(len(순위들) == 1)
    return _비율(sum(같음), len(같음))


def answer_agreement(runs: Sequence[Sequence[Trial]]) -> Optional[float]:
    """같은 건을 여러 번 물었을 때 쓰인 배수가 모든 실행에서 같았던 비율."""
    if len(runs) < 2:
        return None
    같음 = []
    for 시도들 in _건별(runs).values():
        if len(시도들) < 2:
            continue
        배수들 = {tuple(sorted(judge(t).multipliers.items())) for t in 시도들}
        같음.append(len(배수들) == 1)
    return _비율(sum(같음), len(같음))


# ── 저장과 읽기 ──────────────────────────────────────────────────

@dataclass(frozen=True)
class _적어_둔_호출:
    model: str
    input_tokens: int
    output_tokens: int
    seconds: float


def to_records(runs: Sequence[Sequence[Trial]]) -> list[list[dict]]:
    """실행 결과를 파일에 적을 수 있는 모양으로 바꾼다. 건은 id 만 적는다."""
    return [
        [
            {
                "id": t.case["id"], "answer": t.answer, "seconds": t.seconds,
                "calls": [
                    {"model": c.model, "input_tokens": c.input_tokens,
                     "output_tokens": c.output_tokens, "seconds": c.seconds}
                    for c in t.calls
                ],
                "error": t.error,
            }
            for t in run
        ]
        for run in runs
    ]


def from_records(적힌: Sequence[Sequence[dict]], cases: Sequence[dict]) -> list[list[Trial]]:
    """파일에 적어 둔 실행 결과를 다시 읽는다. 측정 규칙을 고친 뒤 다시 채점할 때 쓴다."""
    건들 = {건["id"]: 건 for 건 in cases}
    return [
        [
            Trial(case=건들[줄["id"]], answer=줄["answer"], seconds=줄["seconds"],
                  calls=[_적어_둔_호출(**c) for c in 줄["calls"]], error=줄["error"])
            for 줄 in run
        ]
        for run in 적힌
    ]


# ── 리포트 ───────────────────────────────────────────────────────

# 리포트에 싣는 예시 수의 상한
어긴_예시_수 = 30
양식_예시_수 = 10


def _값_글(v: Optional[float], 퍼센트: bool) -> str:
    if v is None:
        return "-"
    return f"{v * 100:.1f}%" if 퍼센트 else f"{v:.3f}"


def _배수_글(배수: dict[str, float]) -> str:
    return ", ".join(f"{키} {값:g}" for 키, 값 in 배수.items())


def _건_글(건: dict) -> str:
    입력 = 건["input"]
    return (f"조건 {', '.join(입력['conditions']) or '없음'}, "
            f"가성비 {'예' if 입력['value_seeking'] else '아니오'}, 기준 {입력['target']}")


def to_markdown(
    *,
    runs: Sequence[Sequence[Trial]],
    머리말: dict[str, str],
    제목: str,
) -> str:
    """모델 하나의 리포트. 머리말에는 날짜, 문제, 모델 같은 실행 정보를 넣는다."""
    줄 = [f"# {제목}", ""]
    줄 += [f"- {키}: {값}" for 키, 값 in 머리말.items()]
    줄 += [f"- 반복: {len(runs)}번", "", "## 측정값", "",
           "| 항목 | 평균 | 표준편차 | 실행별 |", "| --- | ---: | ---: | --- |"]
    요약들 = [summarize_run(run) for run in runs]
    for 키 in 요약들[0]:
        값들 = [요약[키] for 요약 in 요약들]
        평균, 편차 = mean_and_spread(값들)
        퍼 = 키 not in _퍼센트가_아닌_항목
        줄.append(f"| {키} | {_값_글(평균, 퍼)} | {_값_글(편차, 퍼)} | "
                  f"{', '.join(_값_글(v, 퍼) for v in 값들)} |")
    줄.append(f"| 반복해도 배수가 같았던 건 비율 | {_값_글(answer_agreement(runs), True)} | - | - |")
    줄.append(f"| 반복해도 상위 5개가 같았던 건 비율 | {_값_글(top_agreement(runs), True)} | - | - |")
    편차 = share_spread(runs)
    줄.append(f"| 반복했을 때 비중의 흔들림(표준편차 평균) | "
              f"{'-' if 편차 is None else f'{편차 * 100:.2f}%p'} | - | - |")

    모든_실행 = [t for run in runs for t in run]
    판정들 = [(t, judge(t)) for t in 모든_실행]
    호출_수 = sum(len(t.calls) for t in 모든_실행)
    건수 = {len(run) for run in runs}
    평가 = f"평가 {len(모든_실행)}번" + (f"({건수.pop()}건을 {len(runs)}번)" if len(건수) == 1 else "")
    줄 += ["", f"{평가}, LLM 호출 {호출_수}번이다. "
               f"호출이 실패한 평가 {sum(판정.status == FAILED for _, 판정 in 판정들)}번, "
               f"답이 JSON 객체가 아닌 평가 {sum(판정.status == BAD_FORMAT for _, 판정 in 판정들)}번이다."]

    줄 += ["", "## 판단 기준별", "", "반복 실행을 모두 합쳐 계산했다. 칸의 값은 지킨 수 / 걸린 수다.", "",
           "| 기준 | 항목 | 지킨 비율 | 지킨 수 / 걸린 수 |", "| --- | --- | ---: | ---: |"]
    기준_목록 = [("후기를 찾는 조건", 키, 쪽) for 키, 쪽 in REVIEW_RULE.items()]
    기준_목록 += [(f"검색 목적 {목적}", 키, 쪽) for 목적, 규칙 in PURPOSE_RULES.items() for 키, 쪽 in 규칙.items()]
    for 이름, 키, 쪽 in 기준_목록:
        걸린 = []
        for t, 판정 in 판정들:
            건 = t.case
            if 이름 == "후기를 찾는 조건":
                해당 = 건["expected"].get("review_request")
            else:
                해당 = 건["input"]["search_purpose"] == 이름.removeprefix("검색 목적 ")
            if 해당 and 키 in 판정.checks:
                걸린.append(판정.checks[키])
        줄.append(f"| {이름} | {키} {쪽} | {_값_글(_비율(sum(걸린), len(걸린)), True)} | {sum(걸린)} / {len(걸린)} |")

    줄 += ["", "## 검색 목적별", "", "| 검색 목적 | 건 | 판단 기준을 지킨 비율 | 기준이 없는 항목을 바꾼 비율 | 상위 5개가 달라진 비율 |",
           "| --- | ---: | ---: | ---: | ---: |"]
    for 목적 in PURPOSES:
        그_목적 = [(t, 판정) for t, 판정 in 판정들 if t.case["input"]["search_purpose"] == 목적]
        기준 = [v for _, 판정 in 그_목적 for v in 판정.checks.values()]
        밖 = _규칙_밖_바뀜(그_목적)
        바뀜 = _순위_바뀜(그_목적)
        줄.append(f"| {purpose_name(목적)} | {len(그_목적)} | {_값_글(_비율(sum(기준), len(기준)), True)} | "
                  f"{_값_글(_비율(sum(밖), len(밖)), True)} | {_값_글(_비율(sum(바뀜), len(바뀜)), True)} |")

    줄 += ["", "## 기준이 없는 항목을 바꾼 횟수", "",
           "| 항목 | 올림 | 내림 |", "| --- | ---: | ---: |"]
    올림: Counter = Counter()
    내림: Counter = Counter()
    for _, 판정 in 판정들:
        for 키 in 판정.unruled_changed:
            (올림 if 판정.multipliers[키] > 1.0 else 내림)[키] += 1
    for 키 in sorted(set(올림) | set(내림)):
        줄.append(f"| {키} | {올림[키]} | {내림[키]} |")
    if not (올림 or 내림):
        줄.append("| 없음 | 0 | 0 |")

    어긴: dict[tuple, dict] = {}
    for t, 판정 in 판정들:
        틀린 = [키 for 키, 지킴 in 판정.checks.items() if not 지킴]
        if not 틀린 or 판정.status:
            continue
        항목 = 어긴.setdefault((t.case["id"], tuple(sorted(판정.multipliers.items()))),
                              {"건": t.case, "판정": 판정, "틀린": 틀린, "횟수": 0})
        항목["횟수"] += 1
    줄 += ["", f"## 판단 기준을 어긴 답 ({len(어긴)}가지)", ""]
    if not 어긴:
        줄.append("없다.")
    for 항목 in list(어긴.values())[:어긴_예시_수]:
        건, 판정 = 항목["건"], 항목["판정"]
        방향 = expected_directions(건)
        줄.append(f"- **{건['id']}** ({_건_글(건)}) {len(runs)}번 중 {항목['횟수']}번")
        줄.append(f"  - 기대: {', '.join(f'{키} {방향[키]}' for 키 in 항목['틀린'])}. 답: {_배수_글(판정.multipliers)}")
    if len(어긴) > 어긴_예시_수:
        줄.append(f"- (나머지 {len(어긴) - 어긴_예시_수}가지는 싣지 않았다)")

    양식: Counter = Counter()
    for t, 판정 in 판정들:
        if 판정.status == FAILED:
            양식[f"**{t.case['id']}** {FAILED}. {t.error}"] += 1
        elif 판정.status == BAD_FORMAT:
            양식[f"**{t.case['id']}** {BAD_FORMAT}. 답: {str(t.answer)[:80]!r}"] += 1
        elif 판정.bad_keys or 판정.extra_keys or 판정.missing_keys:
            사유 = [f"{이름}: {', '.join(키들)}" for 이름, 키들 in (
                ("틀린 값", 판정.bad_keys), ("켜지지 않은 항목", 판정.extra_keys), ("빠진 항목", 판정.missing_keys),
            ) if 키들]
            양식[f"**{t.case['id']}** {'. '.join(사유)}. 답: {str(t.answer)[:120]}"] += 1
    줄 += ["", f"## 형식을 못 지킨 답 ({len(양식)}가지)", ""]
    if not 양식:
        줄.append("없다.")
    # 빠진 항목만 있는 답은 흔할 수 있어 뒤에 싣는다
    for 글, 횟수 in sorted(양식.items(), key=lambda 쌍: "** 빠진 항목: " in 쌍[0])[:양식_예시_수]:
        줄.append(f"- {글} ({len(runs)}번 중 {횟수}번)")
    if len(양식) > 양식_예시_수:
        줄.append(f"- (나머지 {len(양식) - 양식_예시_수}가지는 싣지 않았다)")

    줄 += ["", "## 답 예시", "", "첫 실행에서 입력 하나의 검색 목적 다섯 가지를 그대로 옮겼다.", ""]
    첫_입력 = runs[0][0].case["input_id"] if runs and runs[0] else None
    for t in (t for t in runs[0] if t.case["input_id"] == 첫_입력) if 첫_입력 else ():
        판정 = judge(t)
        줄.append(f"- **{t.case['id']}** ({_건_글(t.case)}): "
                  f"{_배수_글(판정.multipliers) if not 판정.status else 판정.status}")

    줄 += ["", "## 원인과 다음 조치", "", "- (여기에 적는다)"]
    return "\n".join(줄)
