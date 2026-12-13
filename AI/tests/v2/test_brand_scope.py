"""브랜드를 말한 검색이 질의 해석, 조건 칩, 조건 수정, 안내 문구까지 이어지는지."""
import asyncio

import pytest

from contracts.query_spec import QuerySpec
from graph.nodes import compose, normalize, refine
from rules.condition_labels import summarize


def _스펙(**값):
    return QuerySpec.model_validate({"request_type": "SEARCH", **값})


def test_질의에_브랜드가_있으면_조건으로_남긴다():
    spec = normalize.with_brand(_스펙(category="skincare", conditions=["닥터지", "촉촉한"]), "닥터지 크림 중 촉촉한 거")

    assert spec.brand == "DR.G"
    # 모델이 문장 조건에 넣은 브랜드 이름은 뺀다. 칩에 두 번 나온다
    assert spec.conditions == ["촉촉한"]


def test_브랜드만_말한_검색은_그_브랜드를_남기고_되묻지_않는다():
    """모델이 브랜드 이름만 조건에 넣어도, 조건에서 빼고 브랜드로 옮긴 뒤 되묻지 않는다."""
    from rules.clarify import needs_clarification

    spec = normalize.with_brand(_스펙(conditions=["라네즈"]), "라네즈 제품 추천해줘")
    assert spec.brand == "LANEIGE" and spec.conditions == []
    assert not needs_clarification(spec)


def test_브랜드가_없는_질의는_브랜드를_비운다():
    assert normalize.with_brand(_스펙(), "촉촉한 수분크림").brand is None
    # 모델이 채워 보낸 값은 쓰지 않는다
    assert normalize.with_brand(_스펙(brand="아무거나"), "촉촉한 수분크림").brand is None


def test_상품_평가와_예산_세트는_브랜드로_좁히지_않는다():
    평가 = QuerySpec.model_validate({"request_type": "EVALUATE", "base_product_ref": "닥터지 수딩 크림"})

    assert normalize.with_brand(평가, "닥터지 수딩 크림 어때?").brand is None


@pytest.mark.parametrize("질의, 답, 기대", [
    ("추천해 줘", "닥터지 크림", "DR.G"),       # 답에서만 말했다
    ("닥터지 제품 추천", "크림", "DR.G"),       # 답에 없으면 원래 질의의 브랜드를 지킨다
    ("닥터지 제품 추천", "헤라 쿠션", "HERA"),  # 둘 다 말했으면 답이 먼저다
    ("추천해 줘", "크림", None),
])
def test_되묻기_답에서_말한_브랜드도_조건으로_남긴다(monkeypatch, 질의, 답, 기대):
    async def 해석(*_args, **_kwargs):
        return _스펙(category="skincare")

    monkeypatch.setattr(normalize, "parse_query", 해석)
    나옴 = asyncio.run(normalize.normalize({
        "raw_query": 질의, "clarify_question": "헤라 같은 브랜드가 있나요?", "clarify_answer": 답,
        "clarify_count": 1,
    }))

    assert 나옴["query_spec"]["brand"] == 기대


def test_조건_칩의_맨_앞에_브랜드를_보인다():
    요약 = summarize(_스펙(brand="DR.G", features={"product_type": "크림"}, conditions=["촉촉한"]), "닥터지 크림")

    assert 요약.conditions == ["브랜드 닥터지", "크림", "촉촉한"]


def test_조건을_추가해도_이전_브랜드를_지키고_새로_말하면_바꾼다():
    바탕 = _스펙(brand="DR.G", category="skincare")

    assert refine._합치기(바탕, _스펙(conditions=["더 촉촉한"])).brand == "DR.G"
    assert refine._합치기(바탕, _스펙(brand="HERA")).brand == "HERA"


def test_브랜드를_빼고_찾았으면_안내한다():
    assert compose.brand_notice(None) is None
    assert compose.brand_notice("DR.G") == "닥터지 제품 중 조건에 맞는 것이 없어, 다른 브랜드에서 찾았어요"
