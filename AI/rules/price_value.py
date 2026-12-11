"""가격 대비 가치. 기준가 대비 현재 가격과 할인율을 섞는다.

    기준가 r     예산 상한이 있으면 그 값, 없으면 같은 카테고리 가격 중앙값
    가격 점수    clamp(100 - 200 × (p / r - 0.8), 0, 100)
                 r 의 80% 이하면 100점, r 과 같으면 60점, r 의 130% 이상이면 0점
    할인 점수    min(1, 할인율 / 0.5) × 100, 할인율 = 1 - 최저가 / 정가
                 할인 0% 는 0점, 50% 이상은 100점. 가성비 점수(rules/value_signal.py)와 같은 눈금이다
    α            가성비 요청이면 0.6, 아니면 0.15
    점수         (1 - α) × 가격 점수 + α × 할인 점수

할인율을 모르면 가격 점수만, 기준가나 현재 가격이 없으면 할인 점수만 쓴다. 둘 다 없으면 None 이다.

예산 3만 원에서 두 제품을 견주면 이렇다.

    제품   정가 → 현재가        가격 점수   할인 점수   일반 검색   가성비 검색
    A      35,000 → 28,000      73.3        40          68.3        53.3
    B      60,000 → 30,000      60          100         66.0        84.0

일반 검색은 예산보다 싼 A 가 조금 위다. 가성비 검색은 할인 폭이 큰 B 가 위다.

예산이 없고 카테고리 중앙값 가격에 할인이 없는 상품은 51점이다. 할인율만 보던 예전 계산의
50점과 거의 같아, 다른 점수 항목과의 눈금이 크게 움직이지 않는다.

DB 없이 받은 값만으로 돈다.
"""
from __future__ import annotations

# 기준가의 이 비율 이하면 가격 점수 100점
싼_끝 = 0.8
# 기준가 대비 비율이 1 오를 때 깎이는 가격 점수
가격_기울기 = 200
# 이 할인율 이상이면 할인 점수 100점
할인_만점 = 0.5
# 할인 점수를 섞는 비중
할인_비중 = 0.15
가성비_할인_비중 = 0.6


def price_score(price: float | None, reference: float | None) -> float | None:
    """기준가 대비 현재 가격 점수. 둘 중 하나라도 없으면 None."""
    if price is None or not reference or reference <= 0:
        return None
    return max(0.0, min(100.0, 100 - 가격_기울기 * (price / reference - 싼_끝)))


def discount_score(lowest_price: float | None, original_price: float | None) -> float | None:
    """할인율 점수. 할인 0% → 0, 50% 이상 → 100. 최저가나 정가가 없으면 None."""
    if lowest_price is None or original_price is None or original_price <= 0:
        return None
    할인율 = max(0.0, 1 - lowest_price / original_price)
    return min(1.0, 할인율 / 할인_만점) * 100


def score(
    price: float | None,
    reference: float | None,
    lowest_price: float | None,
    original_price: float | None,
    value_seeking: bool = False,
) -> float | None:
    """가격 점수와 할인 점수를 섞는다. 한쪽이 없으면 다른 쪽만, 둘 다 없으면 None."""
    가격 = price_score(price, reference)
    할인 = discount_score(lowest_price, original_price)
    if 가격 is None and 할인 is None:
        return None
    if 할인 is None:
        return round(가격, 2)
    if 가격 is None:
        return round(할인, 2)
    α = 가성비_할인_비중 if value_seeking else 할인_비중
    return round((1 - α) * 가격 + α * 할인, 2)
