"""조건 일치. 질의에서 읽은 특징(제형, 커버력 등)과 상품 특징이 맞는 정도.

질의에 특징 조건이 없으면 따질 것이 없으므로 None 이다.
상품에 조건과 비교할 특징이 하나도 없어도 None 이다. 0 으로 두면 맞지 않는
상품으로 읽혀 총점이 부당하게 낮아진다.

제품 종류 일치에 나머지 특징 일치의 평균을 곱한다(rules/product_match.py). 종류가 맞아도 말한
특징이 다르면 점수가 낮다. 질의에 종류가 있는데 상품의 종류를 모르면 절반만 맞은 것으로 본다.
검색 필터가 남긴 종류 모르는 상품의 순위를 낮추기 위해서다. 견줄 특징이 하나라도 있는 상품에서
다른 특징의 정보가 없을 때도 그 특징은 절반만 맞은 것으로 본다.
"""
from __future__ import annotations

from typing import Any

from contracts.score import ScoreContext
from rules.product_match import feature_match_ratio, has_comparable_features


async def query_fit(products: list[dict[str, Any]], ctx: ScoreContext) -> dict[str, float | None]:
    조건 = ctx.query_spec.features
    if not 조건:
        return {p["product_id"]: None for p in products}
    return {p["product_id"]: _점수(조건, p.get("feature_json") or {}) for p in products}


def _점수(조건: dict[str, Any], 특징: dict[str, Any]) -> float | None:
    if not has_comparable_features(조건, 특징):
        return None
    return round(feature_match_ratio(조건, 특징) * 100, 2)
