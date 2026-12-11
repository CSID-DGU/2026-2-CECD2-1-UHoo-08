"""가격 대비 가치. 기준가 대비 현재 가격과 할인율을 함께 본다.

기준가는 예산 상한이 있으면 그 값, 없으면 같은 카테고리 가격 중앙값이다. 가성비 요청이면
할인율 비중을 올린다. 계산은 rules/price_value.py 가 한다.

예산 적합 점수는 상한 안의 상품에 모두 같은 점수를 준다. 상한 안에서 더 싼 상품을 가르는
일은 이 항목이 맡는다.

가격도 할인율도 따질 수 없으면 None 이다.
"""
from __future__ import annotations

from typing import Any

from contracts.score import ScoreContext
from rules.price_value import score


async def price_value(products: list[dict[str, Any]], ctx: ScoreContext) -> dict[str, float | None]:
    상한 = ctx.query_spec.budget.max
    가성비 = ctx.query_spec.value_seeking
    결과: dict[str, float | None] = {}
    for p in products:
        기준가 = 상한 or (ctx.category_stats.get(p.get("category")) or {}).get("median_price")
        결과[p["product_id"]] = score(
            p.get("price"), 기준가, p.get("lowest_price"), p.get("original_price"), 가성비,
        )
    return 결과
