"""환경 적합. 요즘(최근 4주) 날씨가 요구하는 기능을 이 상품이 채우는지.

필요한 기능은 EnvHistory 가 정한다(env_summary.needs, rules/env_needs.py). 상품이 기능을
채우는지는 홈 환경 카드와 같은 규칙으로 본다(rules/env_match.meets). 홈 카드에서 "채운다"고
한 제품이 검색에서는 환경 점수가 낮게 나오는 일이 없게 한다.

    견줄 기능    상품 카테고리와 같은 카테고리의 기능만 본다. 크림에 자외선 차단을 묻지 않는다
    점수        견줄 기능을 모두 채우면 100, 하나도 못 채우면 BASE. 일부면 그 사이
    None        견줄 기능이 없거나 환경 요약이 없으면. 총점에서 빠진다(contracts.score.Scorer)

예를 들어 겨울에 "보습 크림"이 필요하면, 크림은 100 이고 토너는 BASE 다. 같은 때 선크림을
찾으면 자외선 차단이 필요한 날씨가 아니므로 선크림들은 None 이라 환경으로 순위가 흔들리지 않는다.

가중치는 질의가 환경을 물을 때(use_env)만 켜진다(rules/score_weights.py).
"""
from __future__ import annotations

from typing import Any

from contracts.score import ScoreContext
from rules.env_match import meets

# 견줄 기능을 하나도 못 채운 상품의 점수. 0 이면 환경 하나로 다른 항목이 좋은 상품까지
# 맨 아래로 밀린다. 못 채운다는 것은 나쁜 제품이 아니라 이번 날씨에 덜 맞는 제품이다.
BASE = 20


def score_one(product: dict[str, Any], needs: list[dict[str, Any]]) -> float | None:
    카테고리 = product.get("category")
    견줄 = [n for n in needs if not n.get("category") or n.get("category") == 카테고리]
    if not 견줄:
        return None
    채운 = sum(1 for n in 견줄 if meets(n, product))
    return round(BASE + (100 - BASE) * 채운 / len(견줄), 1)


async def env_fit(products: list[dict[str, Any]], ctx: ScoreContext) -> dict[str, float | None]:
    needs = (ctx.env_summary or {}).get("needs") or []
    if not needs:
        return {p["product_id"]: None for p in products}
    return {p["product_id"]: score_one(p, needs) for p in products}
