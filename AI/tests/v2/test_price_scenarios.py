"""멘토링에서 나온 가격 예시가 총점에서도 성립하는지 본다.

예산 3만 원에서 두 제품을 견준다. 성분과 후기는 같고 가격만 다르다.

    A   정가 35,000 → 28,000 (20% 할인)
    B   정가 60,000 → 30,000 (50% 할인)

가격 대비 가치와 가성비는 따로 만든 항목이라, 항목마다 맞아도 총점에서 어긋날 수 있다.
점수 항목은 실제 폴더에서 불러온다. DB 를 읽는 후기와 피부 적합은 같은 값으로 바꿔 끼우고,
가성비가 읽는 상품 마스터와 선호 가중치는 정해 둔 값을 준다.
"""
import pytest

import scorers.value_signal as 가성비_항목
from contracts.query_spec import Budget, QuerySpec, RequestType
from contracts.score import ScoreContext
from rules.score_weights import DEFAULT_WEIGHTS
from services import scoring

예산 = 30000


def _상품(pid, 판매가, 정가):
    return {
        "product_id": pid, "category": "sun", "feature_json": {"product_type": "선크림"},
        "price": 판매가, "lowest_price": 판매가, "original_price": 정가, "similarity": 0.5,
    }


A = _상품("A", 28000, 35000)
B = _상품("B", 30000, 60000)
마스터 = [A, B, *(_상품(f"다른{가격}", 가격, None) for 가격 in (12000, 20000, 45000))]


async def _같은_점수(products, ctx):
    return {p["product_id"]: 70 for p in products}


@pytest.fixture
def 채점(monkeypatch):
    """(상품 순서, {상품: 총점}, {상품: {항목: 점수}}) 를 돌려주는 함수.

    상품은 두 순서로 넣어 본다. 총점이 같아 넣은 순서대로 나온 결과를 통과로 세지 않는다.
    """
    항목들 = {**scoring.load_scorers(), "review": _같은_점수, "personalization": _같은_점수}
    monkeypatch.setattr(scoring, "load_scorers", lambda *_, **__: 항목들)
    monkeypatch.setattr(가성비_항목, "_load_master", lambda: 마스터)

    async def 하기(선호=None, **질의):
        monkeypatch.setattr(가성비_항목, "_load_preference_weight",
                            lambda _: (선호 or {}).get("value_signal"))
        맥락 = ScoreContext(job_id="j1", user_id="u1", query_spec=QuerySpec(
            request_type=RequestType.SEARCH, budget=Budget(max=예산), **질의))
        앞, 뒤 = [await scoring.score_products(상품들, 맥락, 선호, lite=True) for 상품들 in ([A, B], [B, A])]
        순서 = [s["product_id"] for s in 앞]
        assert 순서 == [s["product_id"] for s in 뒤]
        return (순서, {s["product_id"]: s["total"] for s in 앞},
                {s["product_id"]: {i["key"]: i["score"] for i in s["breakdown"]} for s in 앞})

    return 하기


@pytest.mark.asyncio
async def test_일반_검색은_지금_더_싼_상품이_앞이다(채점):
    순서, 총점, 항목 = await 채점()
    assert 순서 == ["A", "B"] and 총점["A"] > 총점["B"]
    assert "value_signal" not in 항목["A"] and "value_signal" not in 항목["B"]


@pytest.mark.asyncio
async def test_가성비_검색은_할인_폭이_큰_상품이_앞이다(채점):
    순서, 총점, 항목 = await 채점(value_seeking=True)
    assert 순서 == ["B", "A"] and 총점["B"] > 총점["A"]
    assert 항목["B"]["value_signal"] > 항목["A"]["value_signal"]


@pytest.mark.asyncio
async def test_가성비_피드백이_쌓이면_일반_검색에서도_가성비_점수가_켜진다(채점):
    _, _, 항목 = await 채점(선호={**DEFAULT_WEIGHTS, "value_signal": 0.1})
    assert "value_signal" in 항목["A"] and "value_signal" in 항목["B"]
