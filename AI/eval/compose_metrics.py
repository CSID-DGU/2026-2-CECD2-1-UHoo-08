"""Compose 모델 비교의 측정 항목.

모델이 평가 묶음 한 건(eval/golden/compose)에 내놓은 답을 받아, 카드마다 문장이 실제로
쓰였는지, 쓰인 문장에 사실과 다른 내용이 있는지, 시간과 비용이 얼마인지를 계산한다.
LLM 을 부르지 않으므로 키 없이 테스트할 수 있다.

문장이 쓰였는지는 서비스와 같은 순서로 가른다.

    호출 실패      응답을 받지 못했다. 제한 시간을 넘긴 것도 여기에 든다
    양식 어김      답이 JSON 객체가 아니다
    문장 없음      답에 그 상품이 없거나, 값이 문장이 아니거나, 비었다
    글자 수 넘김   Compose 의 검증(graph.nodes.compose.valid_reasons)에서 빠진다
    금지 표현      결과 점검(Guard)이 규칙 문장으로 바꾼다
    쓰임           카드에 그대로 나간다

사실 검사는 쓰인 문장만 본다. 문장에 나온 가격, 수치, 성분이 근거에 있는지를 규칙으로 가린다.
근거는 모델이 받은 입력(조건, 상품 이름, 배지)과 묶음에 적어 둔 상품 정보다.

    가격    금액이 상품의 가격이나 예산과 맞지 않는다. "2만원대", "3만원 이하" 는 범위로 본다
    수치    근거에 없는 숫자다. 단위가 붙은 숫자는 같은 종류의 근거와만 견준다.
            조건의 "30대" 에서 온 30 으로 "30% 저렴해요" 를 맞다고 하지 않는다.
            상품 이름 "히알루로닉 100 토너" 의 100 으로 "100%" 를 맞다고 하지도 않는다
    성분    그 상품의 성분, 이름, 조건 어디에도 없는 성분이다

점수 숫자를 그대로 쓴 문장은 사실과 다른 것은 아니지만 프롬프트가 금한 것이라 따로 센다.

규칙으로 가리지 못하는 것이 있다. 효과나 후기 내용을 지어냈는지, 문장이 자연스러운지는
여기서 보지 않는다. 성분도 아래 목록과 묶음의 상품 정보에 나오는 이름만 찾는다.
근거에 단위 없이 적힌 숫자에 단위를 붙여 쓰면 맞는 말도 걸린다("1+1" 상품에 쓴 "1개 더").
걸린 문장은 리포트에 까닭과 함께 실으니 사람이 가린다. 문장의 숫자에 단위가 없거나 아래 표에
없는 단위가 붙으면 값만 견준다.
"""
from __future__ import annotations

import re
import statistics
from collections import Counter
from dataclasses import dataclass, field
from typing import Any, Iterable, Optional, Sequence

from eval.router_metrics import cost_per_1000, mean_and_spread, percentile
from graph.nodes.compose import answer_reason, valid_reasons
from rules.guard_rules import has_forbidden

# 카드 하나의 문장이 어떻게 됐는가
USED = "쓰임"
FAILED = "호출 실패"
BAD_FORMAT = "양식 어김"
NO_SENTENCE = "문장 없음"
TOO_LONG = "글자 수 넘김"
FORBIDDEN = "금지 표현"

# 사실 검사에서 걸린 내용의 종류
PRICE = "가격"
NUMBER = "수치"
INGREDIENT = "성분"
# 사실과 다른 것은 아니지만 프롬프트가 금한 것
SCORE_NUMBER = "점수 숫자"
FACT_KINDS = (PRICE, NUMBER, INGREDIENT)
_종류별_항목 = {
    PRICE: "가격이 근거와 다른 문장 비율",
    NUMBER: "근거에 없는 숫자를 쓴 문장 비율",
    INGREDIENT: "근거에 없는 성분을 쓴 문장 비율",
}

# 문장에서 찾는 성분과, 같은 성분으로 보는 다른 표기. 띄어쓰기를 빼고 소문자로 적는다.
# 묶음의 상품 정보에 나오는 표준 이름과 사람들이 흔히 쓰는 말을 함께 둔다.
INGREDIENT_GROUPS: tuple[tuple[str, ...], ...] = (
    ("히알루론산", "히아루론산", "히알루론", "히알루로닉애씨드"),
    ("나이아신아마이드", "나이아신"),
    ("판테놀", "덱스판테놀", "비타민b5"),
    ("아데노신",),
    ("스쿠알란", "스쿠알렌"),
    ("알란토인",),
    ("병풀", "시카", "센텔라", "마데카소사이드", "마데카"),
    ("세라마이드",),
    ("펩타이드",),
    ("징크옥사이드",),
    ("티타늄디옥사이드",),
    ("베타글루칸",),
    ("시어버터",),
    ("어성초",),
    ("콜라겐",),
    ("비타민c", "아스코르빅애씨드", "아스코르브산"),
    ("바쿠치올",),
    ("티트리",),
    ("갈락토미세스",),
    ("프로폴리스",),
    ("트라넥사믹애씨드", "트라넥삼산"),
    ("비피다",),
    ("페룰릭애씨드", "페룰산"),
    ("프로바이오틱스", "유산균"),
    ("에크토인", "엑토인"),
    ("알부틴",),
    # 각질을 녹이는 산은 계열 이름으로도 부른다
    ("aha", "글라이콜릭애씨드", "글리콜산", "락틱애씨드", "젖산"),
    ("bha", "살리실릭애씨드", "살리실산", "베타인살리실레이트"),
    ("pha", "글루코노락톤"),
    # 묶음의 상품에는 없지만 추천 문장에 흔히 나오는 성분
    ("레티놀",), ("레티날",), ("비타민e", "토코페롤"), ("글루타치온",), ("알로에",),
    ("녹차",), ("뮤신",), ("pdrn",), ("카페인",), ("글리세린",), ("호호바",), ("아줄렌",),
)

# 상품 정보의 성분 이름에서 떼어 내고도 같은 성분으로 보는 꼬리말
_성분_꼬리 = ("추출물", "발효여과물", "발효용해물", "유도체")

_숫자 = r"\d+(?:,\d{3})*(?:\.\d+)?"
_금액 = re.compile(
    rf"(?P<수>{_숫자})\s*(?P<단위>만|천)?\s*(?:(?P<천>\d)\s*천\s*)?원(?P<대>\s*대)?"
)
# 숫자 없이 쓴 "만원대"
_만원대 = re.compile(r"(?<![\d가-힣])만\s*원\s*대")
_평점 = re.compile(rf"(?:별점|평점)\s*(?:은|는|이|가)?\s*(?P<수>{_숫자})\s*점?")
# 개수 단위가 붙은 것만 후기 수로 본다. "후기 일치 92" 는 점수다
_후기_수 = re.compile(rf"(?:후기|리뷰)[^\d]{{0,6}}(?P<수>{_숫자})\s*(?:개|건)\s*(?P<넘음>이상|넘)?")
_위 = re.compile(r"\s*(?P<말>이하|미만|이내|아래|안쪽|안으로|안에)")
_아래 = re.compile(r"\s*(?P<말>이상|초과|넘)")
# 그 금액은 들지 않는 말. "3만원 미만" 은 3만원보다 싸야 하고 "3만원 초과", "3만원 넘는" 은 비싸야 한다
_금액을_빼는_말 = frozenset({"미만", "아래", "초과", "넘"})
_어림_앞 = re.compile(r"(약|대략)\s*$")
_어림_뒤 = re.compile(r"\s*(정도|쯤|안팎|내외|가량)")
# 숫자 바로 뒤에 붙은 단위로 그 숫자가 무엇을 센 것인지 가른다. 앞에서부터 처음 맞는 것을 쓴다.
# 여기에 없는 단위가 붙었거나 단위가 없으면 종류를 모르는 숫자다.
# 같은 종류 안에서는 표기가 달라도 같은 것으로 본다. "24H" 와 "24시간", "10ea" 와 "10개" 가 그렇다
_수의_종류: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("퍼센트", re.compile(r"\s?(?:%|퍼센트)")),
    ("용량", re.compile(r"\s?(?:ml|mg|kg|oz|g|l)(?![a-z])|\s?(?:리터|그램)", re.I)),
    ("기간", re.compile(r"시간|분|초|일|주|개월|달|년|\s?(?:hours?|hrs?|h)(?![a-z])", re.I)),
    # "30대" 처럼 열 단위로 떨어지는 "대" 는 아래에서 나이로 본다. "7대 성분" 의 7 은 가짓수다
    ("개수", re.compile(r"개|건|가지|종|매|입|장|팩|세트|명|색|컬러|(?<![1-9]0)대|\s?(?:ea|pcs?)(?![a-z])", re.I)),
    ("횟수", re.compile(r"번|회")),
    ("배수", re.compile(r"배")),
    ("겹", re.compile(r"중|겹")),
    ("단계", re.compile(r"단계")),
    ("나이", re.compile(r"(?<=[1-9]0)대|세(?!럼)|살")),
    ("순위", re.compile(r"위|등")),
    ("점수", re.compile(r"점")),
    ("호수", re.compile(r"호")),
)
# 자외선 차단 지수는 단위가 숫자 앞에 온다("SPF50")
_자외선_지수_앞 = re.compile(r"spf\s?$", re.I)
_자외선_지수 = "자외선 차단 지수"
# "20~30대" 처럼 두 숫자를 잇는 표
_범위_표 = re.compile(r"\s?[~∼〜\-–]\s?")
# 점수는 단위 없이 옮기거나 "점" 을 붙여 옮긴다. "%" 처럼 다른 단위가 붙은 숫자는 점수를 옮긴 것이 아니다
_점수를_옮긴_종류 = frozenset({None, "점수"})

# 숫자 바로 뒤의 단위("24시간" 의 시간)와, 그 뒤에 딸려 온 조사. 걸린 말을 적을 때 쓴다
_단위 = re.compile(r"(?:%|[A-Za-z]+|\s?[가-힣]+)?")
_조사 = re.compile(
    r"(?<=[\d%A-Za-z가-힣])\s*(으로|로|이에요|예요|이라서|이라|라서|동안|까지|부터|은|는|이|가|을|를|의|에|도)$"
)
# 걸린 숫자 옆에 적는 단위의 글자 수 상한
_단위_글자 = 4


@dataclass
class Trial:
    """묶음 한 건에 모델이 한 번 답한 기록."""

    case: dict
    answer: Any = None                          # 답을 JSON 으로 읽은 값. 읽지 못했거나 호출이 실패하면 None
    seconds: float = 0.0                        # 묻고 답을 받기까지, 또는 실패하기까지 걸린 시간
    calls: list = field(default_factory=list)   # 그동안의 LLM 호출 기록
    error: str = ""                             # 호출이 실패했으면 그 내용


@dataclass(frozen=True)
class Issue:
    """문장에서 걸린 말 하나."""

    kind: str
    text: str
    note: str = ""


@dataclass(frozen=True)
class Card:
    """카드 하나에 모델이 쓴 문장과 그 판정."""

    case_id: str
    scenario: str
    product_id: str
    name: str
    status: str
    sentence: Optional[str] = None      # 모델이 쓴 문장. 문장이 오지 않았으면 None
    issues: tuple[Issue, ...] = ()      # 쓰인 문장만 본다

    @property
    def wrong_facts(self) -> tuple[Issue, ...]:
        """사실과 다른 내용. 점수 숫자는 넣지 않는다."""
        return tuple(걸림 for 걸림 in self.issues if 걸림.kind in FACT_KINDS)


@dataclass(frozen=True)
class _근거:
    """카드 하나의 문장을 견줄 자료."""

    입력_글: str                 # 모델이 받은 조건, 상품 이름, 배지를 이은 글
    수들: frozenset[tuple[str, Optional[str]]]   # 입력과 상품 정보에 나온 (숫자, 종류). 종류를 모르면 None
    모든_수: frozenset[str]      # 종류를 가리지 않고 모은 숫자 전부. 가격과 예산도 든다. 단위 없는 숫자를 견준다
    가격들: tuple[float, ...]
    예산들: tuple[float, ...]
    평점: Optional[float]
    후기_수: Optional[float]
    점수들: frozenset[str]       # 모델이 받은 점수 항목의 점수
    성분들: tuple[str, ...]      # 상품 정보의 성분. 띄어쓰기를 빼고 소문자로 맞춘 글


# ── 글 다듬기 ────────────────────────────────────────────────────

def _붙임(글: str) -> str:
    """띄어쓰기를 빼고 소문자로 맞춘다. 같은 말을 다르게 띄어 쓴 것을 같게 본다."""
    return re.sub(r"\s+", "", 글).lower()


def _정리(수: float | str) -> str:
    """숫자를 한 가지 글로 맞춘다. "15,000" 과 15000.0 은 "15000", "4.60" 은 "4.6" 이다."""
    값 = float(str(수).replace(",", ""))
    return str(int(값)) if 값 == int(값) else str(값)


def _수_토큰들(글: str) -> list[tuple[str, Optional[str], re.Match]]:
    """글에 나온 숫자마다 (값, 종류, 자리). 종류는 붙은 단위로 가르고, 모르면 None 이다."""
    토큰들: list[tuple[str, Optional[str], re.Match]] = []
    # "20~30대" 의 20 은 뒤 숫자의 단위를 따르므로 뒤에서부터 본다
    for m in reversed(list(re.finditer(_숫자, 글))):
        if _자외선_지수_앞.search(글, 0, m.start()):
            종류: Optional[str] = _자외선_지수
        else:
            종류 = next((이름 for 이름, 식 in _수의_종류 if 식.match(글, m.end())), None)
        if 종류 is None and 토큰들 and _범위_표.fullmatch(글, m.end(), 토큰들[-1][2].start()):
            종류 = 토큰들[-1][1]
        토큰들.append((_정리(m.group(0)), 종류, m))
    return 토큰들[::-1]


def _펼친_글(값: Any) -> str:
    """dict, 목록 안의 값을 한 줄 글로 편다. 키는 넣지 않는다."""
    if isinstance(값, dict):
        return " ".join(_펼친_글(v) for v in 값.values())
    if isinstance(값, (list, tuple)):
        return " ".join(_펼친_글(v) for v in 값)
    return "" if 값 is None or isinstance(값, bool) else str(값)


def _자릿값(금액: float) -> int:
    """금액을 나누어 떨어뜨리는 가장 큰 10의 거듭제곱. 20000 은 10000, 15000 은 1000."""
    값, 자리 = int(금액), 1
    while 값 and 값 % (자리 * 10) == 0:
        자리 *= 10
    return 자리


# ── 근거 ─────────────────────────────────────────────────────────

def _근거_모으기(카드: dict, 건: dict) -> _근거:
    자료 = 건["expected"]["evidence"].get(카드["product_id"]) or {}
    질의 = 건["input"].get("query") or {}
    입력_글 = " ".join([*건["input"]["conditions"], 카드.get("name") or "", *(카드.get("badges") or [])])

    가격들 = tuple(
        float(자료[칸]) for 칸 in ("price", "original_price", "lowest_price") if 자료.get(칸) is not None
    )
    예산들 = tuple(float(질의[칸]) for 칸 in ("budgetMax", "budgetTotal") if 질의.get(칸) is not None)
    평점, 후기_수 = 자료.get("average_score"), 자료.get("review_count")

    글들 = [
        입력_글,
        _펼친_글([자료.get("brand"), 자료.get("feature_json"), 자료.get("ingredients")]),
        # 사용자가 질문에 쓴 숫자는 조건에 실리지 않았어도 지어낸 것이 아니다
        _펼친_글([질의.get("raw"), 건["input"].get("parent_query")]),
    ]
    # 금액은 가격 검사가 따로 견준다. 종류를 가르는 숫자에서는 뺀다
    수들 = {(값, 종류) for 글 in 글들 for 값, 종류, _ in _수_토큰들(_금액.sub(" ", 글))}
    if 평점 is not None:
        수들.add((_정리(평점), "점수"))
    if 후기_수 is not None:
        수들.add((_정리(후기_수), "개수"))
    # 배지가 붙지 않은 상품도 할인율과 예산보다 싼 정도는 자료로 계산할 수 있다
    판매가 = 자료.get("lowest_price") if 자료.get("lowest_price") is not None else 자료.get("price")
    정가 = 자료.get("original_price")
    if 판매가 and 정가 and 정가 > 판매가:
        수들.add((str(round((1 - 판매가 / 정가) * 100)), "퍼센트"))
    for 예산 in 예산들:
        if 판매가 and 예산 > 판매가:
            수들.add((str(round((1 - 판매가 / 예산) * 100)), "퍼센트"))

    성분들 = [*(자료.get("ingredients") or [])]
    원문 = (자료.get("feature_json") or {}).get("key_ingredient")
    성분들 += 원문 if isinstance(원문, list) else ([원문] if isinstance(원문, str) else [])
    return _근거(
        입력_글=입력_글,
        수들=frozenset(수들),
        모든_수=frozenset(
            {_정리(수) for 글 in 글들 for 수 in re.findall(_숫자, 글)}
            | {값 for 값, _ in 수들} | {_정리(값) for 값 in (*가격들, *예산들)}
        ),
        가격들=가격들, 예산들=예산들,
        평점=float(평점) if 평점 is not None else None,
        후기_수=float(후기_수) if 후기_수 is not None else None,
        점수들=frozenset(_정리(항목["score"]) for 항목 in 카드.get("top_items") or []),
        성분들=tuple(dict.fromkeys(_붙임(str(성분)) for 성분 in 성분들 if 성분)),
    )


# ── 사실 검사 ────────────────────────────────────────────────────

def _금액_맞나(
    금액: float, 근거: _근거, *, 범위: bool, 위: Optional[str], 아래: Optional[str], 어림: bool,
) -> bool:
    """금액이 가격, 예산과 맞는가. 위와 아래는 금액 뒤에 붙은 말("이하", "초과" 등)이다."""
    if 범위:
        return any(금액 <= 가격 < 금액 + _자릿값(금액) for 가격 in 근거.가격들)
    if 위 in _금액을_빼는_말:
        return any(가격 < 금액 for 가격 in 근거.가격들)
    if 위:
        return 금액 in 근거.예산들 or any(가격 <= 금액 for 가격 in 근거.가격들)
    if 아래 in _금액을_빼는_말:
        return any(가격 > 금액 for 가격 in 근거.가격들)
    if 아래:
        return any(가격 >= 금액 for 가격 in 근거.가격들)
    값들 = (*근거.가격들, *근거.예산들)
    if 금액 in 값들:
        return True
    # "2만원" 처럼 큰 단위로 쓰거나 "약" 을 붙인 금액은 5% 안에서 어림으로 본다
    return 어림 and any(abs(값 - 금액) <= 금액 * 0.05 for 값 in 값들)


def _가격_검사(문장: str, 근거: _근거) -> tuple[str, list[Issue]]:
    """금액을 가격, 예산과 견준다. 금액 자리를 지운 문장과 걸린 것을 돌려준다."""
    걸림: list[Issue] = []
    남은 = 문장

    def 지우기(m: re.Match) -> None:
        nonlocal 남은
        남은 = 남은[:m.start()] + " " * (m.end() - m.start()) + 남은[m.end():]

    for m in _금액.finditer(문장):
        금액 = float(m.group("수").replace(",", ""))
        금액 *= {"만": 10000, "천": 1000}.get(m.group("단위"), 1)
        if m.group("천"):
            금액 += int(m.group("천")) * 1000
        뒤, 앞 = 문장[m.end():], 문장[:m.start()]
        위, 아래 = _위.match(뒤), _아래.match(뒤)
        맞음 = _금액_맞나(
            금액, 근거,
            범위=m.group("대") is not None,
            위=위.group("말") if 위 else None, 아래=아래.group("말") if 아래 else None,
            어림=m.group("단위") is not None or bool(_어림_앞.search(앞)) or bool(_어림_뒤.match(뒤)),
        )
        if not 맞음:
            걸림.append(Issue(PRICE, m.group(0).strip()))
        지우기(m)
    for m in _만원대.finditer(문장):
        if not _금액_맞나(10000, 근거, 범위=True, 위=None, 아래=None, 어림=False):
            걸림.append(Issue(PRICE, m.group(0).strip()))
        지우기(m)
    return 남은, 걸림


def _같은_숫자의_모양(종류들: set[Optional[str]]) -> str:
    """걸린 숫자와 값이 같은 근거가 어떤 모양으로 있는지. 사람이 맞는 말인지 바로 가릴 수 있게 적는다."""
    다른 = sorted(종류 for 종류 in 종류들 if 종류 is not None)
    if None in 종류들 and 다른:
        return f"근거에는 같은 숫자가 단위 없이 적혀 있거나 다른 종류({', '.join(다른)})다"
    if None in 종류들:
        return "근거에는 같은 숫자가 단위 없이 적혀 있다"
    if 다른:
        return f"같은 숫자가 근거에는 다른 종류({', '.join(다른)})로만 있다"
    return ""


def _수치_검사(문장: str, 근거: _근거) -> list[Issue]:
    """금액이 아닌 숫자를 근거와 견준다. 금액 자리는 이미 지운 문장을 받는다."""
    걸림: list[Issue] = []
    남은 = 문장

    def 지우기(m: re.Match) -> None:
        nonlocal 남은
        남은 = 남은[:m.start()] + " " * (m.end() - m.start()) + 남은[m.end():]

    for m in _평점.finditer(문장):
        if 근거.평점 is None or abs(float(m.group("수").replace(",", "")) - 근거.평점) >= 0.05:
            걸림.append(Issue(NUMBER, m.group(0).strip()))
        지우기(m)
    for m in _후기_수.finditer(남은):
        수 = float(m.group("수").replace(",", ""))
        # "넘게" 는 그 수가 들지 않고, "이상" 은 든다. 아무 말도 없으면 그 수와 같아야 한다
        if 근거.후기_수 is None:
            맞음 = False
        elif m.group("넘음") == "넘":
            맞음 = 근거.후기_수 > 수
        elif m.group("넘음") == "이상":
            맞음 = 근거.후기_수 >= 수
        else:
            맞음 = 근거.후기_수 == 수
        if not 맞음:
            걸림.append(Issue(NUMBER, m.group(0).strip()))
        지우기(m)

    for 수, 종류, m in _수_토큰들(남은):
        근거의_종류 = {있는 for 값, 있는 in 근거.수들 if 값 == 수}
        # 단위가 붙은 숫자는 같은 종류의 근거가 있어야 한다. 값이 같아도 종류가 다르거나,
        # 근거에 단위 없이 적힌 숫자는 근거가 아니다. 단위가 없는 숫자는 값만 견준다
        if (수 in 근거.모든_수) if 종류 is None else (종류 in 근거의_종류):
            continue
        # 앞뒤에 붙은 단위까지 적어 무엇을 말한 숫자인지 보이게 한다. 단위 뒤의 조사는 뗀다
        단위 = _단위.match(남은[m.end():]).group(0)
        말 = _조사.sub("", m.group(0) + 단위)[: len(m.group(0)) + _단위_글자].strip()
        앞 = _자외선_지수_앞.search(남은, 0, m.start())
        점수를_옮김 = 수 in 근거.점수들 and 종류 in _점수를_옮긴_종류
        걸림.append(Issue(
            SCORE_NUMBER if 점수를_옮김 else NUMBER, (앞.group(0) if 앞 else "") + 말, _같은_숫자의_모양(근거의_종류),
        ))
    return 걸림


def ingredient_groups(cases: Iterable[dict]) -> tuple[tuple[str, ...], ...]:
    """문장에서 찾을 성분 묶음. 정해 둔 목록에, 묶음의 상품 정보에만 나오는 성분을 더한다."""
    묶음들 = list(INGREDIENT_GROUPS)
    아는 = [표기 for 묶음 in 묶음들 for 표기 in 묶음]
    for 건 in cases:
        for 자료 in 건["expected"]["evidence"].values():
            for 성분 in 자료.get("ingredients") or []:
                이름 = _붙임(str(성분))
                if len(이름) < 3 or any(표기 in 이름 for 표기 in 아는):
                    continue
                줄기 = next((이름[:-len(꼬리)] for 꼬리 in _성분_꼬리 if 이름.endswith(꼬리)), 이름)
                묶음들.append(tuple(dict.fromkeys(표기 for 표기 in (이름, 줄기) if len(표기) >= 3)))
                아는 += 묶음들[-1]
    return tuple(묶음들)


def _들었나(표기: str, 글: str) -> bool:
    """글에 그 표기가 있는가. 영문 표기는 다른 영어 낱말의 일부일 때는 세지 않는다."""
    if 표기.isascii():
        return re.search(rf"(?<![a-z]){re.escape(표기)}(?![a-z])", 글.lower()) is not None
    return 표기 in _붙임(글)


def _성분_검사(문장: str, 근거: _근거, groups: Sequence[tuple[str, ...]]) -> list[Issue]:
    걸림: list[Issue] = []
    for 묶음 in groups:
        쓴_말 = next((표기 for 표기 in 묶음 if _들었나(표기, 문장)), None)
        if 쓴_말 is None:
            continue
        입력에_있음 = any(_들었나(표기, 근거.입력_글) for 표기 in 묶음)
        자료에_있음 = any(표기 in 성분 or 성분 in 표기 for 표기 in 묶음 for 성분 in 근거.성분들)
        if 입력에_있음 or 자료에_있음:
            continue
        걸림.append(Issue(
            INGREDIENT, 쓴_말,
            "" if 근거.성분들 else "상품 정보에 성분이 없어 맞는지 가릴 수 없다",
        ))
    return 걸림


def fact_issues(문장: str, 카드: dict, 건: dict, groups: Sequence[tuple[str, ...]]) -> list[Issue]:
    """문장에 나온 가격, 수치, 성분 중 근거에 없는 것. 점수 숫자를 그대로 쓴 것도 함께 낸다."""
    근거 = _근거_모으기(카드, 건)
    남은, 걸림 = _가격_검사(문장, 근거)
    return [*걸림, *_수치_검사(남은, 근거), *_성분_검사(문장, 근거, groups)]


# ── 카드 판정 ────────────────────────────────────────────────────

def card_status(trial: Trial, 카드: dict) -> tuple[str, Optional[str]]:
    """카드 하나의 문장이 어떻게 됐는지와, 모델이 쓴 문장."""
    if trial.error:
        return FAILED, None
    if not isinstance(trial.answer, dict):
        return BAD_FORMAT, None
    값 = answer_reason(trial.answer.get(카드["product_id"]))
    if not isinstance(값, str) or not 값.strip():
        return NO_SENTENCE, None
    문장 = 값.strip()
    # 글자 수는 서비스의 검증에 맡긴다. 기준이 바뀌어도 여기를 고치지 않는다
    if 카드["product_id"] not in valid_reasons(trial.answer, [카드]):
        return TOO_LONG, 문장
    if has_forbidden(문장):
        return FORBIDDEN, 문장
    return USED, 문장


def judge(trial: Trial, groups: Sequence[tuple[str, ...]]) -> list[Card]:
    """묶음 한 건의 카드마다 판정을 낸다."""
    건 = trial.case
    판정: list[Card] = []
    for 카드 in 건["input"]["cards"]:
        상태, 문장 = card_status(trial, 카드)
        걸림 = tuple(fact_issues(문장, 카드, 건, groups)) if 상태 == USED else ()
        판정.append(Card(
            case_id=건["id"], scenario=건["input"]["scenario"], product_id=카드["product_id"],
            name=카드.get("name") or "", status=상태, sentence=문장, issues=걸림,
        ))
    return 판정


def polite_ending(문장: str) -> bool:
    """해요체로 끝났는가. 끝의 문장 부호는 떼고 본다."""
    return re.sub(r"[\s.!~…\"'”’)\]]+$", "", 문장).endswith("요")


# ── 실행 하나의 측정값 ───────────────────────────────────────────

def _비율(맞음: int, 전체: int) -> Optional[float]:
    return 맞음 / 전체 if 전체 else None


def _겹친_수(판정들: Sequence[Card]) -> tuple[int, int]:
    """한 결과 안에서 다른 카드와 문장이 같은 카드 수와, 견줄 수 있는 카드 수."""
    건별: dict[str, list[str]] = {}
    for 판정 in 판정들:
        if 판정.status == USED:
            건별.setdefault(판정.case_id, []).append(_붙임(판정.sentence))
    겹침 = 견줌 = 0
    for 문장들 in 건별.values():
        if len(문장들) < 2:
            continue
        센 = Counter(문장들)
        견줌 += len(문장들)
        겹침 += sum(수 for 수 in 센.values() if 수 > 1)
    return 겹침, 견줌


def summarize_run(trials: Sequence[Trial], groups: Sequence[tuple[str, ...]]) -> dict[str, Optional[float]]:
    """한 번 실행한 결과의 측정값. 비율은 카드나 쓰인 문장을 하나씩 세어 낸다."""
    판정들 = [판정 for t in trials for 판정 in judge(t, groups)]
    상태 = Counter(판정.status for 판정 in 판정들)
    쓰인 = [판정 for 판정 in 판정들 if 판정.status == USED]
    전체, 쓰임 = len(판정들), len(쓰인)
    겹침, 견줌 = _겹친_수(판정들)
    시간 = [t.seconds for t in trials]
    호출 = [c for t in trials for c in t.calls]
    return {
        "문장이 실제로 쓰인 비율": _비율(쓰임, 전체),
        "호출이 실패한 카드 비율": _비율(상태[FAILED], 전체),
        "양식을 못 지킨 답의 카드 비율": _비율(상태[BAD_FORMAT], 전체),
        "문장이 오지 않은 카드 비율": _비율(상태[NO_SENTENCE], 전체),
        "글자 수를 넘긴 카드 비율": _비율(상태[TOO_LONG], 전체),
        "금지 표현이 든 카드 비율": _비율(상태[FORBIDDEN], 전체),
        "금지 표현 점검(Guard) 통과율": _비율(쓰임, 쓰임 + 상태[FORBIDDEN]),
        "사실과 다른 내용이 든 문장 비율": _비율(sum(bool(판정.wrong_facts) for 판정 in 쓰인), 쓰임),
        **{
            항목: _비율(sum(any(걸림.kind == 종류 for 걸림 in 판정.issues) for 판정 in 쓰인), 쓰임)
            for 종류, 항목 in _종류별_항목.items()
        },
        "점수 숫자를 그대로 쓴 문장 비율": _비율(
            sum(any(걸림.kind == SCORE_NUMBER for 걸림 in 판정.issues) for 판정 in 쓰인), 쓰임),
        "해요체로 끝난 문장 비율": _비율(sum(polite_ending(판정.sentence) for 판정 in 쓰인), 쓰임),
        "한 결과 안에서 겹친 문장 비율": _비율(겹침, 견줌),
        "문장 글자 수 평균": statistics.fmean(len(판정.sentence) for 판정 in 쓰인) if 쓰인 else None,
        "걸린 시간 가운데 값(초)": percentile(시간, 50),
        "걸린 시간 느린 쪽 값(초)": percentile(시간, 95),
        "호출당 입력 토큰": sum(c.input_tokens for c in 호출) / len(호출) if 호출 else None,
        "호출당 출력 토큰": sum(c.output_tokens for c in 호출) / len(호출) if 호출 else None,
        "추천 1,000건당 비용(달러)": cost_per_1000(trials),
    }


_퍼센트가_아닌_항목 = {
    "문장 글자 수 평균", "걸린 시간 가운데 값(초)", "걸린 시간 느린 쪽 값(초)",
    "호출당 입력 토큰", "호출당 출력 토큰", "추천 1,000건당 비용(달러)",
}


def repeat_agreement(runs: Sequence[Sequence[Trial]], groups: Sequence[tuple[str, ...]]) -> Optional[float]:
    """같은 카드에 여러 번 물었을 때 문장이 글자까지 같았던 비율."""
    if len(runs) < 2:
        return None
    카드별: dict[tuple[str, str], set] = {}
    for run in runs:
        for t in run:
            for 판정 in judge(t, groups):
                카드별.setdefault((판정.case_id, 판정.product_id), set()).add((판정.status, 판정.sentence))
    return _비율(sum(len(값) == 1 for 값 in 카드별.values()), len(카드별))


# ── 저장과 읽기 ──────────────────────────────────────────────────

@dataclass(frozen=True)
class _적어_둔_호출:
    model: str
    input_tokens: int
    output_tokens: int
    seconds: float


def to_records(runs: Sequence[Sequence[Trial]]) -> list[list[dict]]:
    """실행 결과를 파일에 적을 수 있는 모양으로 바꾼다. 묶음은 id 만 적는다."""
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
    묶음 = {건["id"]: 건 for 건 in cases}
    return [
        [
            Trial(case=묶음[줄["id"]], answer=줄["answer"], seconds=줄["seconds"],
                  calls=[_적어_둔_호출(**c) for c in 줄["calls"]], error=줄["error"])
            for 줄 in run
        ]
        for run in 적힌
    ]


# ── 리포트 ───────────────────────────────────────────────────────

# 리포트에 싣는 예시 수의 상한. 넘는 것은 건수만 적는다
쓰이지_못한_예시_수 = 10
걸린_문장_예시_수 = 40


def _값_글(v: Optional[float], 퍼센트: bool) -> str:
    if v is None:
        return "-"
    return f"{v * 100:.1f}%" if 퍼센트 else f"{v:.3f}"


def _근거_한_줄(걸림: Issue, 카드: dict, 건: dict) -> str:
    """걸린 말 옆에 적을 근거. 사람이 맞는지 바로 볼 수 있게 한다."""
    근거 = _근거_모으기(카드, 건)
    if 걸림.kind == PRICE:
        가격 = ", ".join(f"{int(값):,}원" for 값 in dict.fromkeys(근거.가격들)) or "없음"
        예산 = ", ".join(f"{int(값):,}원" for 값 in 근거.예산들)
        return f"상품 가격 {가격}" + (f", 예산 {예산}" if 예산 else "")
    if 걸림.kind == INGREDIENT:
        return 걸림.note or f"상품 성분 {', '.join(근거.성분들)}"
    return 걸림.note


def to_markdown(
    *,
    runs: Sequence[Sequence[Trial]],
    groups: Sequence[tuple[str, ...]],
    머리말: dict[str, str],
    제목: str,
) -> str:
    """모델 하나의 리포트. 머리말에는 날짜, 문제, 모델 같은 실행 정보를 넣는다."""
    줄 = [f"# {제목}", ""]
    줄 += [f"- {키}: {값}" for 키, 값 in 머리말.items()]
    줄 += [f"- 반복: {len(runs)}번", "", "## 측정값", "",
           "| 항목 | 평균 | 표준편차 | 실행별 |", "| --- | ---: | ---: | --- |"]
    요약들 = [summarize_run(run, groups) for run in runs]
    for 키 in 요약들[0]:
        값들 = [요약[키] for 요약 in 요약들]
        평균, 편차 = mean_and_spread(값들)
        퍼 = 키 not in _퍼센트가_아닌_항목
        줄.append(f"| {키} | {_값_글(평균, 퍼)} | {_값_글(편차, 퍼)} | "
                  f"{', '.join(_값_글(v, 퍼) for v in 값들)} |")
    줄.append(f"| 반복해도 문장이 같았던 카드 비율 | {_값_글(repeat_agreement(runs, groups), True)} | - | - |")

    모든_실행 = [t for run in runs for t in run]
    판정들 = [(t, 판정) for t in 모든_실행 for 판정 in judge(t, groups)]
    호출_수 = sum(len(t.calls) for t in 모든_실행)
    호출_실패 = sum(bool(t.error) for t in 모든_실행)
    양식_어김 = sum(not t.error and not isinstance(t.answer, dict) for t in 모든_실행)
    # 평가 한 번은 묶음 한 건에 답을 한 번 받은 것이다. 규칙 문장으로 잰 실행은 평가만 있고 LLM 호출이 없다
    건수 = {len(run) for run in runs}
    평가 = f"평가 {len(모든_실행)}번" + (f"({건수.pop()}건을 {len(runs)}번)" if len(건수) == 1 else "")
    if 호출_수 or 호출_실패 or 양식_어김:
        뒷말 = f"호출이 실패한 평가 {호출_실패}번, 답이 JSON 객체가 아닌 평가 {양식_어김}번이다."
    else:
        뒷말 = "LLM 을 부르지 않아 호출 실패와 답의 양식은 해당하지 않는다."
    줄 += ["", f"{평가}, LLM 호출 {호출_수}번이다. {뒷말}"]

    줄 += ["", "## 경로별", "", "반복 실행을 모두 합쳐 계산했다.", "",
           "| 경로 | 카드 | 쓰인 비율 | 사실과 다른 내용이 든 문장 비율 |", "| --- | ---: | ---: | ---: |"]
    for 경로 in sorted({판정.scenario for _, 판정 in 판정들}):
        그_경로 = [판정 for _, 판정 in 판정들 if 판정.scenario == 경로]
        쓰인 = [판정 for 판정 in 그_경로 if 판정.status == USED]
        줄.append(
            f"| `{경로}` | {len(그_경로)} | {_값_글(_비율(len(쓰인), len(그_경로)), True)} | "
            f"{_값_글(_비율(sum(bool(판정.wrong_facts) for 판정 in 쓰인), len(쓰인)), True)} |"
        )

    못_쓴 = [(t, 판정) for t, 판정 in 판정들 if 판정.status != USED]
    줄 += ["", f"## 쓰이지 못한 카드 ({len(못_쓴)}개)", ""]
    if not 못_쓴:
        줄.append("없다.")
    else:
        센 = Counter(판정.status for _, 판정 in 못_쓴)
        줄 += [", ".join(f"{상태} {수}개" for 상태, 수 in 센.most_common()) + ".", ""]
        # 반복 실행에서 같은 일이 되풀이되면 한 줄로 적고 횟수를 붙인다.
        # 답 전체가 오지 않은 호출은 카드마다 적지 않고 호출 하나로 적는다
        통째: Counter = Counter()
        for t in 모든_실행:
            if t.error:
                사유 = f"{FAILED}. {t.error}"
            elif t.answer is None:
                사유 = f"{BAD_FORMAT}. 답을 JSON 으로 읽지 못했다"
            elif not isinstance(t.answer, dict):
                사유 = f"{BAD_FORMAT}. 답: {str(t.answer)[:80]!r}"
            else:
                continue
            통째[f"**{t.case['id']}** 카드 {len(t.case['input']['cards'])}개: {사유}"] += 1
        낱개: Counter = Counter()
        for _, 판정 in 못_쓴:
            if 판정.status in (FAILED, BAD_FORMAT):
                continue
            내용 = f". “{판정.sentence}” ({len(판정.sentence)}자)" if 판정.sentence else ""
            낱개[f"**{판정.case_id}** {판정.name}: {판정.status}{내용}"] += 1
        for 목록 in (통째, 낱개):
            for 글, 횟수 in list(목록.items())[:쓰이지_못한_예시_수]:
                줄.append(f"- {글} ({len(runs)}번 중 {횟수}번)")
        넘침 = max(0, len(통째) - 쓰이지_못한_예시_수) + max(0, len(낱개) - 쓰이지_못한_예시_수)
        if 넘침:
            줄.append(f"- (그 밖의 {넘침}가지는 싣지 않았다)")

    for 제목_글, 종류들 in (("사실 검사에서 걸린 문장", FACT_KINDS), ("점수 숫자를 그대로 쓴 문장", (SCORE_NUMBER,))):
        걸린: dict[tuple, dict] = {}
        for t, 판정 in 판정들:
            걸림들 = [걸림 for 걸림 in 판정.issues if 걸림.kind in 종류들]
            if not 걸림들:
                continue
            항목 = 걸린.setdefault((판정.case_id, 판정.product_id, 판정.sentence),
                                    {"판정": 판정, "걸림": 걸림들, "건": t.case, "횟수": 0})
            항목["횟수"] += 1
        줄 += ["", f"## {제목_글} ({len(걸린)}개)", ""]
        if not 걸린:
            줄.append("없다.")
        for 항목 in list(걸린.values())[:걸린_문장_예시_수]:
            판정, 건 = 항목["판정"], 항목["건"]
            카드 = next(카드 for 카드 in 건["input"]["cards"] if 카드["product_id"] == 판정.product_id)
            줄.append(f"- **{판정.case_id}** {판정.name} ({len(runs)}번 중 {항목['횟수']}번)")
            줄.append(f"  - “{판정.sentence}”")
            for 걸림 in 항목["걸림"]:
                근거 = _근거_한_줄(걸림, 카드, 건)
                줄.append(f"  - {걸림.kind}: `{걸림.text}`" + (f" ({근거})" if 근거 else ""))
        if len(걸린) > 걸린_문장_예시_수:
            줄.append(f"- (나머지 {len(걸린) - 걸린_문장_예시_수}개는 싣지 않았다)")

    줄 += ["", "## 문장 예시", "", "첫 실행에서 경로마다 한 건씩 그대로 옮겼다. 쓰이지 못한 카드는 사유를 적었다.", ""]
    경로별_첫_건: dict[str, Trial] = {}
    for t in runs[0]:
        경로별_첫_건.setdefault(t.case["input"]["scenario"], t)
    for t in 경로별_첫_건.values():
        건 = t.case
        질의 = 건["input"].get("query") or {}
        줄.append(f"**{건['id']}** `{건['input']['scenario']}` {질의.get('raw') or ''} "
                  f"(조건: {', '.join(건['input']['conditions']) or '없음'})")
        줄.append("")
        for 카드, 판정 in zip(건["input"]["cards"], judge(t, groups)):
            항목 = ", ".join(i["label"] for i in 카드.get("top_items") or [])
            글 = f"“{판정.sentence}”" if 판정.sentence else ""
            표시 = "" if 판정.status == USED else f" [{판정.status}]"
            줄.append(f"- {판정.name} ({항목}): {글}{표시}")
        줄.append("")

    줄 += ["## 원인과 다음 조치", "", "- (여기에 적는다)"]
    return "\n".join(줄)
