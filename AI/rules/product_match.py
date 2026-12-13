"""상품 정보와 조건을 비교하는 순수 계산.

예전 점수 에이전트(agents/score_agent)와 상품 특징 검색(services/feature_matcher)이
쓰던 계산을 여기로 모았다. 그 모듈들은 DB, LLM 모듈을 최상단에서 불러오기
때문에, 점수 항목이 그대로 가져다 쓰면 키 없이는 점수 항목을 불러오지도 못한다.
계산은 한 곳에만 두고 예전 모듈도 이 함수를 부른다.
"""
from __future__ import annotations

from typing import Any

from rules.product_types import matches, product_types

# 순서가 있는 특징 값. 거리가 멀수록 덜 맞는다.
_순서형: dict[str, dict[str, int]] = {
    "coverage":      {"가벼운": 1, "중간": 2, "높음": 3},
    "lasting_power": {"낮음": 1, "중간": 2, "높음": 3},
    "texture":       {"가벼운": 1, "중간": 2, "진한": 3},
}
# 순서형 값이 한 칸 멀어질 때마다 깎는 비율
_순서_한_칸_감점 = 0.4

# 순서로 늘어놓기 어렵지만 서로 가까운 값. 순서형의 한 칸과 같은 만큼 깎는다
_가까운_값: dict[str, tuple[set[str], ...]] = {
    "finish": ({"매트", "세미매트"}, {"촉촉", "글로우"}),
}

# 질의에 제품 종류가 있는데 상품의 종류를 모를 때 주는 일치 정도. 검색 필터는 종류를 모르는
# 상품을 남기므로, 여기서 종류가 맞는 상품보다 순위를 낮춘다. 맞을 수도 틀릴 수도 있어 절반이다
종류_모름_일치 = 0.5

# 질의에 말한 특징이 상품 정보에 없을 때 주는 일치 정도. 빼고 계산하면 정보가 빈 상품이 특징까지
# 맞는 상품과 같은 점수를 받는다
특징_모름_일치 = 0.5

# 할인율 점수. 할인이 없으면 이 점수, 상한 할인율 이상이면 100
할인_없음_점수 = 50
할인_상한 = 0.5

# 사용자 프로필 값(BE) → 상품 feature_json 값
_피부_타입 = {
    "OILY": "지성",
    "DRY": "건성",
    "NORMAL": "중성",
    "COMBINATION": "복합",
    "OILY_DEHYDRATED": "복합",   # BE 가 보내는 값
    "DEHYDRATED_OILY": "복합",   # 예전 값. 이미 저장된 프로필을 위해 남긴다
    "SENSITIVE": "민감",
}
_피부_고민 = {
    # BE 가 보내는 값. 상품 feature_json 의 skin_concern 에 있는 말로 바꾼다
    "SENSITIVE": "진정",
    "DEHYDRATED": "보습",
    "WRINKLE": "주름",
    "BRIGHTENING": "미백",
    "PORE": "모공",
    # 예전 값. 이미 저장된 프로필을 위해 남긴다
    "SENSITIVITY": "민감",
    "ACNE": "트러블",
    "ATOPY": "진정",
    "WHITENING": "미백",
    "SEBUM": "모공",
    "DARK_CIRCLE": "다크서클",
}


def _종류_일치(원하는: Any, product_feat: dict[str, Any]) -> float:
    """제품 종류 일치 정도. 동의어, 묶음, 종류가 여럿인 상품은 rules/product_types.py 를 따른다."""
    맞음 = matches(원하는, product_types(product_feat))
    if 맞음 is None:
        return 종류_모름_일치
    return 1.0 if 맞음 else 0.0


def has_comparable_features(query_feat: dict[str, Any], product_feat: dict[str, Any]) -> bool:
    """조건 특징 중 상품과 견줄 수 있는 항목이 하나라도 있는지.

    제품 종류는 상품이 모르더라도 견줄 수 있는 것으로 본다. 모르는 상품의 순위를 낮추려면
    점수가 있어야 한다.
    """
    return any(
        qval is not None and (key == "product_type" or product_feat.get(key) is not None)
        for key, qval in query_feat.items()
    )


def _값_일치(key: str, 원하는: Any, 상품값: Any) -> float:
    """특징 값 하나와 하나가 맞는 정도."""
    if key in _순서형:
        q = _순서형[key].get(str(원하는), 0)
        p = _순서형[key].get(str(상품값), 0)
        return max(0.0, 1.0 - abs(q - p) * _순서_한_칸_감점) if q and p else 0.0
    if isinstance(원하는, bool) or isinstance(상품값, bool):
        return 1.0 if 원하는 == 상품값 else 0.0
    if str(원하는) == str(상품값):
        return 1.0
    if {str(원하는), str(상품값)} in _가까운_값.get(key, ()):
        return 1.0 - _순서_한_칸_감점
    return 0.0


def _특징_일치(key: str, 원하는: Any, 상품값: Any) -> float:
    """특징 하나가 맞는 정도.

    양쪽이 목록이면(피부 고민, 성분) 원하는 것 중 상품에 있는 비율이다. 한쪽만 목록이면 가장 잘
    맞는 값을 쓴다. "촉촉하고 광나는"은 [촉촉, 글로우] 로 읽히는데 상품의 마무리감은 값이 하나라,
    둘 중 하나면 맞는 것으로 본다.
    """
    if isinstance(원하는, list) and isinstance(상품값, list):
        return len(set(원하는) & set(상품값)) / max(len(원하는), 1)
    원하는들 = 원하는 if isinstance(원하는, list) else [원하는]
    상품값들 = 상품값 if isinstance(상품값, list) else [상품값]
    return max((_값_일치(key, q, p) for q in 원하는들 for p in 상품값들), default=0.0)


def feature_match_ratio(query_feat: dict[str, Any], product_feat: dict[str, Any]) -> float:
    """조건 특징과 상품 특징이 맞는 정도 0~1. 비교할 항목이 없으면 0.

    제품 종류 일치에 나머지 특징 일치의 평균을 곱한다. 종류를 특징과 나란히 평균 내면, 검색 필터를
    지난 상품은 종류가 거의 다 맞아서 말한 특징이 정반대인 상품도 절반을 받는다.
    """
    if not has_comparable_features(query_feat, product_feat):
        return 0.0
    종류 = query_feat.get("product_type")
    종류_점수 = 1.0 if 종류 is None else _종류_일치(종류, product_feat)
    특징들 = [
        특징_모름_일치 if product_feat.get(key) is None
        else _특징_일치(key, qval, product_feat[key])
        for key, qval in query_feat.items()
        if qval is not None and key != "product_type"
    ]
    return 종류_점수 * (sum(특징들) / len(특징들) if 특징들 else 1.0)


def discount_score(lowest_price: int | None, original_price: int | None) -> int | None:
    """할인율 점수. 할인 0% → 50, 50% 이상 → 100, 사이 선형. 가격이 없으면 None."""
    if lowest_price is None or original_price is None or original_price <= 0:
        return None
    if lowest_price >= original_price:
        return 할인_없음_점수
    비율 = 1 - lowest_price / original_price
    if 비율 >= 할인_상한:
        return 100
    return int(할인_없음_점수 + 비율 * (100 - 할인_없음_점수) / 할인_상한)


def _퍼스널_컬러(value: str | None) -> str | None:
    """SPRING_WARM, AUTUMN_MUTE → 웜톤, SUMMER_COOL, WINTER_COOL → 쿨톤, 그 밖 → 뉴트럴."""
    if not value:
        return None
    v = value.upper()
    if "WARM" in v or "AUTUMN" in v:
        return "웜톤"
    if "COOL" in v:
        return "쿨톤"
    return "뉴트럴"


def norm_skin_type(value: str | None) -> str | None:
    if not value:
        return None
    return _피부_타입.get(value.upper())


def norm_concerns(values: list[str]) -> list[str]:
    return [_피부_고민.get(v.upper(), v) for v in values]


def profile_checks(user_profile: dict[str, Any], feature_json: dict[str, Any] | None) -> list[bool]:
    """프로필과 상품 특징을 비교한 결과. 양쪽에 값이 있는 항목만 담는다.

    퍼스널 컬러는 같거나 상품이 뉴트럴이면 맞다. 피부 고민은 하나라도 겹치면 맞다.
    """
    if not feature_json:
        return []

    결과: list[bool] = []

    색 = _퍼스널_컬러(user_profile.get("personal_color"))
    상품_색 = feature_json.get("personal_color")
    if 색 and 상품_색:
        결과.append(색 == 상품_색 or 상품_색 == "뉴트럴")

    피부 = norm_skin_type(user_profile.get("skin_type"))
    상품_피부 = feature_json.get("skin_type")
    if 피부 and 상품_피부:
        결과.append(피부 == 상품_피부)

    고민 = set(norm_concerns(user_profile.get("skin_concerns") or []))
    상품_고민 = set(feature_json.get("skin_concern") or [])
    if 고민 and 상품_고민:
        결과.append(bool(고민 & 상품_고민))

    return 결과
