"""제품 종류(feature_json.product_type)의 표준 목록과 비교 규칙.

상품 추출, 질의 해석, 검색 필터, 점수, 평가가 모두 이 목록을 쓴다. 목록이 파일마다
따로 있으면 상품을 넣는 경로마다 다른 값이 들어가고, 질의의 종류와 상품의 종류가
글자가 달라 맞지 않는다.

    종류        카테고리마다 허용하는 표준 이름. 톤업크림처럼 두 카테고리에 다 있는 것도 있다
    동의어      다른 표기를 표준 이름으로 바꾼다. 예: 스킨은 토너, 선세럼은 선에센스
    묶음        질의 종류가 묶음 이름이면 묶음 안의 종류도 맞는다. 예: 크림으로 찾으면 젤크림도 맞다
                반대로는 맞지 않는다. 젤크림으로 찾을 때 그냥 크림은 맞지 않는다
    여러 종류   경계가 모호한 상품은 종류를 두 개까지 목록으로 가진다. 하나라도 맞으면 맞는다
                예: 틴티드 립세럼은 ["립세럼", "틴트"]

공백과 대소문자는 따지지 않는다. "선 크림"과 "선크림"은 같다.

DB, LLM 없이 받은 값만으로 판단한다.
"""
from __future__ import annotations

from typing import Any

# 카테고리마다 허용하는 표준 종류. 상품에는 이 이름으로 저장한다
CATEGORY_TYPES: dict[str, tuple[str, ...]] = {
    "base": (
        "쿠션", "파운데이션", "스킨틴트", "비비크림", "씨씨크림", "톤업크림",
        "메이크업베이스", "프라이머", "컨실러", "컬러코렉터", "파우더", "팩트",
        "메이크업픽서",
    ),
    "sun": (
        "선크림", "선로션", "선젤", "선밀크", "선에센스", "선스틱", "선쿠션",
        "선스프레이", "선파우더",
    ),
    "lip": (
        "틴트", "립스틱", "립글로스", "립밤", "립오일", "립세럼", "립라이너", "립펜슬",
        "립베이스", "립마스크", "립스크럽", "립플럼퍼",
    ),
    "skincare": (
        "토너", "패드", "미스트", "부스터", "에센스", "세럼", "앰플", "로션", "크림",
        "젤크림", "아이크림", "톤업크림", "밤", "오일", "시트마스크", "슬리핑팩",
        "워시오프팩", "스팟패치", "클렌징폼", "클렌징젤", "클렌징오일", "클렌징밤",
        "클렌징워터", "클렌징밀크", "립앤아이리무버", "필링", "스크럽",
    ),
    "eye": ("아이섀도", "아이라이너", "마스카라", "아이브로우", "아이프라이머"),
    "cheek": ("블러셔", "하이라이터", "쉐딩"),
}

# 프롬프트에 적는 카테고리 이름
CATEGORY_NAMES: dict[str, str] = {
    "base": "베이스 메이크업",
    "sun": "선케어",
    "lip": "립 메이크업",
    "skincare": "스킨케어",
    "eye": "아이 메이크업",
    "cheek": "치크 메이크업",
}

# 카테고리마다 묶음 이름과 그 안의 종류. 묶음 이름이 종류이기도 하면(크림) 그 종류도 맞는다.
# 클렌저, 마스크팩은 질의에서만 쓰는 이름이라 상품에 저장하지 않는다
GROUPS: dict[str, dict[str, tuple[str, ...]]] = {
    "sun": {
        "선크림": ("선로션", "선젤", "선밀크", "선에센스"),
    },
    "skincare": {
        "크림": ("젤크림", "아이크림", "톤업크림", "밤"),
        "세럼": ("앰플",),
        "클렌저": (
            "클렌징폼", "클렌징젤", "클렌징오일", "클렌징밤", "클렌징워터", "클렌징밀크",
            "립앤아이리무버",
        ),
        "마스크팩": ("시트마스크", "슬리핑팩", "워시오프팩"),
    },
}

# 다른 표기 → 표준 이름
SYNONYMS: dict[str, str] = {
    "비비": "비비크림",
    "bb크림": "비비크림",
    "씨씨": "씨씨크림",
    "cc크림": "씨씨크림",
    "픽서": "메이크업픽서",
    "세팅스프레이": "메이크업픽서",
    "선세럼": "선에센스",
    "선미스트": "선스프레이",
    "선팩트": "선쿠션",
    "썬크림": "선크림",
    "선스크린": "선크림",
    "썬스크린": "선크림",
    "립에센스": "립세럼",
    "립프라이머": "립베이스",
    "립틴트": "틴트",
    "스킨": "토너",
    "토너패드": "패드",
    "에멀전": "로션",
    "에멀젼": "로션",
    "모이스처라이저": "로션",
    "겔크림": "젤크림",
    "수분크림": "크림",
    "퍼스트에센스": "부스터",
    "시트팩": "시트마스크",
    "수면팩": "슬리핑팩",
    "섀도": "아이섀도",
    "쉐도우": "아이섀도",
    "아이쉐도우": "아이섀도",
    "눈썹펜슬": "아이브로우",
    "브로우": "아이브로우",
    "블러쉬": "블러셔",
    "치크": "블러셔",
    "컨투어": "쉐딩",
}

# 상품 하나가 가질 수 있는 종류 수. 경계가 모호한 상품만 두 개를 쓴다
MAX_TYPES = 2


def _열쇠(값: str) -> str:
    return "".join(값.split()).casefold()


def _표준_사전() -> dict[str, str]:
    사전: dict[str, str] = {}
    for 종류들 in CATEGORY_TYPES.values():
        for 종류 in 종류들:
            사전[_열쇠(종류)] = 종류
    for 묶음들 in GROUPS.values():
        for 이름 in 묶음들:
            사전[_열쇠(이름)] = 이름
    for 다른_표기, 표준 in SYNONYMS.items():
        사전[_열쇠(다른_표기)] = 표준
    return 사전


_표준 = _표준_사전()


def allowed_types(category: str | None) -> tuple[str, ...]:
    """그 카테고리에서 상품에 저장할 수 있는 종류. 모르는 카테고리면 빈 튜플."""
    return CATEGORY_TYPES.get(category or "", ())


def _카테고리에_있다(종류: str, category: str | None) -> bool:
    if category is None:
        return True
    return 종류 in allowed_types(category) or 종류 in GROUPS.get(category, {})


def canonical(값: Any, category: str | None = None) -> str | None:
    """표준 종류 이름. 동의어는 표준 이름으로 바꾸고, 목록에 없으면 None 이다.

    category 를 주면 그 카테고리의 종류나 묶음 이름만 받는다. 질의는 묶음 이름(크림,
    클렌저)으로 찾을 수 있으므로 묶음 이름도 돌려준다.
    """
    if not isinstance(값, str) or not 값.strip():
        return None
    표준 = _표준.get(_열쇠(값))
    if 표준 is None or not _카테고리에_있다(표준, category):
        return None
    return 표준


def product_types(feature_json: dict[str, Any] | None, category: str | None = None) -> list[str]:
    """상품의 표준 종류 목록. 종류를 모르면 빈 목록이다.

    product_type 은 문자열 하나이거나, 경계가 모호한 상품이면 목록이다. 목록에 없는
    값은 버리고, 같은 종류는 한 번만 남기고, 앞에서부터 MAX_TYPES 개까지 쓴다.
    """
    값 = (feature_json or {}).get("product_type")
    값들 = 값 if isinstance(값, list) else [값]
    종류들: list[str] = []
    for 하나 in 값들:
        표준 = canonical(하나, category)
        if 표준 and 표준 not in 종류들:
            종류들.append(표준)
    return 종류들[:MAX_TYPES]


def broader(종류: str, category: str | None = None) -> str:
    """그 종류를 담은 묶음 이름. 묶음에 들지 않으면 그대로 돌려준다.

    예: 젤크림은 크림, 선로션은 선크림, 클렌징폼은 클렌저. 기준 상품 하나로 비슷한 상품을
    찾을 때, 종류가 잘게 나뉘어 결과가 지나치게 좁아지지 않게 쓴다.
    """
    후보들 = [GROUPS.get(category, {})] if category is not None else list(GROUPS.values())
    for 묶음들 in 후보들:
        for 이름, 안 in 묶음들.items():
            if 종류 in 안:
                return 이름
    return 종류


# 문장에서 종류 이름을 찾을 때 긴 이름부터 본다
_긴_이름부터 = sorted(_표준, key=len, reverse=True)


def _종류_찾기(문장: str) -> tuple[set[str], str]:
    """(문장에 쓰인 종류의 표준 이름들, 종류 이름을 뺀 나머지 글). 띄어쓰기는 무시한다.

    긴 이름부터 찾고, 이미 찾은 이름 안에 든 짧은 이름은 따로 세지 않는다. "스킨틴트" 안의
    "스킨"(토너), "선크림" 안의 "크림" 은 그 종류를 말한 것이 아니다.
    """
    글 = _열쇠(문장)
    쓴_자리 = [False] * len(글)
    찾은: set[str] = set()
    for 열쇠 in _긴_이름부터:
        시작 = 글.find(열쇠)
        while 시작 != -1:
            끝 = 시작 + len(열쇠)
            if not any(쓴_자리[시작:끝]):
                쓴_자리[시작:끝] = [True] * len(열쇠)
                찾은.add(_표준[열쇠])
            시작 = 글.find(열쇠, 시작 + 1)
    # 종류 이름이 있던 자리는 빈칸으로 둔다. 앞뒤 글자가 붙어 없던 말이 생기지 않게 한다
    return 찾은, "".join(" " if 쓴 else 글자 for 글자, 쓴 in zip(글, 쓴_자리))


def _문장_속_종류(문장: str) -> set[str]:
    return _종류_찾기(문장)[0]


def mentioned(종류: Any, 문장: str | None) -> bool:
    """문장에 그 종류의 이름이 있는지. 동의어와 그 종류를 담은 묶음 이름도 본다.

    예: "토너" 는 "스킨으로 바꿔줘" 에, "젤크림" 은 "크림으로" 에 있다. "스킨틴트로" 에는
    토너가 없다. 질의 해석이 문장에 없는 종류를 지어냈는지 볼 때 쓴다.
    """
    표준 = canonical(종류)
    if 표준 is None or not 문장:
        return False
    return bool({표준, broader(표준)} & _문장_속_종류(문장))


def category_mentioned(category: str | None, 문장: str | None) -> bool:
    """문장에 그 카테고리를 가리키는 말이 있는지. 카테고리 이름("스킨케어", "립")이나
    그 카테고리의 종류 이름("토너", "틴트")을 본다."""
    if not category or not 문장:
        return False
    이름 = CATEGORY_NAMES.get(category)
    if 이름:
        글 = _열쇠(문장)
        if _열쇠(이름) in 글 or _열쇠(이름.split()[0]) in 글:
            return True
    return any(mentioned(종류, 문장) for 종류 in allowed_types(category))


def category_of_type(종류: Any, category: str | None, 문장: str | None) -> str | None:
    """종류가 카테고리와 어긋날 때, 문장에서 말한 종류에 맞는 카테고리를 돌려준다.

    질의 해석 모델이 "아이크림" 을 종류로는 맞게 읽고 카테고리는 눈 화장으로 고르는 일이
    있다. 그대로 두면 눈 화장 상품에서만 찾는다.

    바로잡을 근거가 없으면 받은 카테고리를 그대로 돌려준다.
        종류가 목록에 없거나, 두 카테고리에 다 있는 종류(톤업크림)다
        문장에 그 종류를 가리키는 말이 없다. 모델이 지어낸 종류일 수 있다
        문장에 받은 카테고리를 가리키는 말이 있다. "크림 블러셔" 는 크림이 아니라 치크다
    """
    표준 = canonical(종류)
    if category is None or 표준 is None or not 문장 or _카테고리에_있다(표준, category):
        return category
    맞는 = [이름 for 이름 in CATEGORY_TYPES if _카테고리에_있다(표준, 이름)]
    if len(맞는) != 1:
        return category
    찾은, 나머지 = _종류_찾기(문장)
    if not {표준, broader(표준)} & 찾은:
        return category
    # "아이크림" 안의 "아이" 를 눈 화장으로 읽지 않도록 종류 이름을 뺀 글에서 찾는다
    카테고리_말 = _열쇠(CATEGORY_NAMES.get(category, category).split()[0])
    if 카테고리_말 in 나머지 or any(_카테고리에_있다(하나, category) for 하나 in 찾은):
        return category
    return 맞는[0]


def _넓힌_종류(원하는: str, category: str | None) -> set[str]:
    if category is not None:
        묶음 = GROUPS.get(category, {}).get(원하는, ())
    else:
        묶음 = next((묶음들[원하는] for 묶음들 in GROUPS.values() if 원하는 in 묶음들), ())
    return {원하는, *묶음}


def matches(원하는: Any, 상품_종류: list[str], category: str | None = None) -> bool | None:
    """질의 종류에 상품이 맞는지. 상품의 종류를 모르면 None 이다.

    상품_종류 는 product_types 가 돌려준 목록이다. 질의 종류가 목록에 없는 값이면
    글자가 같은 상품만 맞는다.
    """
    if not 상품_종류:
        return None
    표준 = canonical(원하는, category)
    if 표준 is None:
        글자 = _열쇠(str(원하는))
        return any(_열쇠(종류) == 글자 for 종류 in 상품_종류)
    return bool(_넓힌_종류(표준, category) & set(상품_종류))
