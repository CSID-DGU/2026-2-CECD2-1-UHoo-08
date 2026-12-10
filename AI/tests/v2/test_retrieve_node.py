"""Retrieve 노드가 지켜야 할 성질.

경로마다 찾는 방법이 다르다. 잘못 고르면 예산 세트의 칸이 비거나, 조건 수정이
이전 결과와 이어지지 않는다.
"""
import sys
import types

import pytest

from graph.nodes import retrieve as 노드
from services import job_store, product_meta, search_text


@pytest.fixture
def 대역(monkeypatch):
    """임베딩, 상품 검색, 상품 정보를 가짜로 둔다.

    임베딩은 문장을 그대로 담은 벡터처럼 다룬다. 상품 검색은 (문장, 카테고리)마다
    정해 둔 결과를 돌려준다.
    """
    def 세우기(검색표: dict | None = None, 메타: dict | None = None, 맥락_벡터=None,
               최근: tuple[str, ...] = ()):
        기록: dict = {"임베딩": [], "검색": [], "맥락": [], "최근": []}
        검색표 = 검색표 or {}
        메타 = 메타 or {}

        async def embed(text):
            기록["임베딩"].append(text)
            return [text]

        async def query_vector(spec, raw_query, *, user_id, extra_conditions=()):
            문장 = search_text.build(spec, raw_query, extra_conditions)
            기록["맥락"].append((문장, user_id))
            return 문장, (맥락_벡터 if 맥락_벡터 is not None else ([문장] if 문장 else None))

        def match_products(vec, category, count, exclude_ids=None):
            기록["검색"].append((vec[0], category, count))
            return 검색표.get((vec[0], category), [])

        async def ensure(있던, ids):
            return {**있던, **{pid: 메타[pid] for pid in ids if pid in 메타}}

        async def recent_queries(user_id, *, exclude_job_id=None, limit=3, days=30):
            기록["최근"].append((user_id, exclude_job_id))
            return list(최근)

        monkeypatch.setattr(search_text, "embed", embed)
        monkeypatch.setattr(search_text, "query_vector", query_vector)
        monkeypatch.setattr(product_meta, "ensure", ensure)
        monkeypatch.setattr(job_store, "recent_queries", recent_queries)
        모듈 = types.SimpleNamespace(match_products=match_products)
        import db
        monkeypatch.setitem(sys.modules, "db.vector_search", 모듈)
        monkeypatch.setattr(db, "vector_search", 모듈, raising=False)
        return 기록

    return 세우기


def _찾은(*쌍):
    return [{"product_id": pid, "similarity": s} for pid, s in 쌍]


def _메타(*ids, **값):
    return {pid: {"name": pid, "price": 20000, "feature_json": {}, **값} for pid in ids}


@pytest.mark.asyncio
async def test_기본은_질의_문장으로_찾는다(대역):
    기록 = 대역({("쿠션", "base"): _찾은(("p1", 0.9), ("p2", 0.8))}, _메타("p1", "p2"))
    나옴 = await 노드.retrieve({
        "scenario": "S2_SEARCH", "raw_query": "쿠션", "user_id": "u1",
        "query_spec": {"request_type": "SEARCH", "category": "base"},
    })
    assert 기록["검색"] == [("쿠션", "base", 노드.기본_검색_수)]
    assert 나옴["candidates"] == [
        {"product_id": "p1", "source": "retrieve", "similarity": 0.9},
        {"product_id": "p2", "source": "retrieve", "similarity": 0.8},
    ]
    assert set(나옴["product_meta"]) == {"p1", "p2"}
    assert 나옴["intent_vector"] == ["쿠션"]


@pytest.mark.asyncio
async def test_찾은_후보에_예산_필터를_건다(대역):
    대역({("쿠션", None): _찾은(("p1", 0.9), ("p2", 0.8))},
         {**_메타("p1", price=40000), **_메타("p2", price=20000)})
    나옴 = await 노드.retrieve({
        "scenario": "S2_SEARCH", "raw_query": "쿠션",
        "query_spec": {"request_type": "SEARCH", "budget": {"max": 30000}},
    })
    assert [c["product_id"] for c in 나옴["candidates"]] == ["p2"]


@pytest.mark.asyncio
async def test_검색할_말이_없으면_후보_없이_넘긴다(대역):
    기록 = 대역()
    나옴 = await 노드.retrieve({"scenario": "S2_SEARCH", "raw_query": ""})
    assert 나옴 == {"candidates": [], "intent_vector": None, "history_vector": None}
    assert 기록["검색"] == []


@pytest.mark.asyncio
async def test_환경_요청이면_필요한_기능을_검색_문장에_더한다(대역):
    기록 = 대역()
    await 노드.retrieve({
        "scenario": "S2_SEARCH", "raw_query": "선크림",
        "query_spec": {"request_type": "SEARCH", "use_env": True},
        "env_summary": {"needs": [{"key": "UV_PROTECT", "conditions": ["자외선 차단"]}]},
    })
    assert 기록["맥락"][0][0] == "선크림 자외선 차단"


@pytest.mark.asyncio
async def test_환경을_쓰지_않는_요청이면_환경_조건을_더하지_않는다(대역):
    기록 = 대역()
    await 노드.retrieve({
        "scenario": "S2_SEARCH", "raw_query": "선크림",
        "query_spec": {"request_type": "SEARCH"},
        "env_summary": {"needs": [{"key": "UV_PROTECT", "conditions": ["자외선 차단"]}]},
    })
    assert 기록["맥락"][0][0] == "선크림"


@pytest.mark.asyncio
async def test_조건_수정_재정렬은_새로_찾지_않고_이전_후보를_거른다(대역, monkeypatch):
    """남은 후보가 충분하면 새로 찾지 않는다."""
    monkeypatch.setattr(노드, "채울_수", 1)
    monkeypatch.setattr(노드, "재검색_기준", 1)
    기록 = 대역(메타={**_메타("p1", price=40000), **_메타("p2")})
    나옴 = await 노드.retrieve({
        "scenario": "S7_REFINE", "refine_mode": "RERANK", "raw_query": "더 저렴한 걸로",
        "query_spec": {"request_type": "REFINE", "budget": {"max": 30000}},
        "candidates": [{"product_id": "p1", "source": "retrieve", "similarity": 0.9},
                       {"product_id": "p2", "source": "retrieve", "similarity": 0.8}],
    })
    assert 기록["검색"] == []
    assert 나옴["candidates"] == [{"product_id": "p2", "source": "rerank", "similarity": 0.8}]
    assert 나옴["intent_vector"] == ["더 저렴한 걸로"]
    assert 나옴["refine_fallback"] is False


def _재정렬_요청(상한, *후보_ids):
    return {
        "scenario": "S7_REFINE", "refine_mode": "RERANK", "raw_query": "더 저렴한 걸로",
        "query_spec": {"request_type": "REFINE", "category": "base", "budget": {"max": 상한},
                       "features": {"product_type": "쿠션"}},
        "candidates": [{"product_id": pid, "source": "retrieve", "similarity": 0.9}
                       for pid in 후보_ids],
    }


@pytest.mark.asyncio
async def test_조건_수정에서_예산을_지킨_후보가_없으면_예산_밖_저렴한_순으로_채운다(대역, monkeypatch):
    monkeypatch.setattr(노드, "채울_수", 2)
    monkeypatch.setattr(노드, "재검색_기준", 0)
    쿠션 = {"feature_json": {"product_type": "쿠션"}}
    기록 = 대역(
        {("더 저렴한 걸로 쿠션 제품.", "base"): _찾은(("비싼", 0.9), ("중간", 0.8), ("싼", 0.7))},
        {**_메타("이전", price=25000, **쿠션), **_메타("비싼", price=40000, **쿠션),
         **_메타("중간", price=30000, **쿠션), **_메타("싼", price=22000, **쿠션)},
    )
    나옴 = await 노드.retrieve(_재정렬_요청(19000, "이전"))
    assert 기록["검색"] == [("더 저렴한 걸로 쿠션 제품.", "base", 노드.채울_검색_수)]
    assert [(후보["product_id"], 후보.get("over_budget")) for 후보 in 나옴["candidates"]] == [
        ("싼", True), ("중간", True),
    ]
    assert 나옴["budget_overflow"] == {"budget_max": 19000, "within": 0, "filled": 2}


@pytest.mark.asyncio
async def test_예산_밖으로_채울_때도_종류가_다른_상품과_가격을_모르는_상품은_넣지_않는다(대역, monkeypatch):
    monkeypatch.setattr(노드, "채울_수", 3)
    대역(
        {("더 저렴한 걸로 쿠션 제품.", "base"): _찾은(("파데", 0.9), ("모름", 0.8), ("쿠션", 0.7))},
        {**_메타("파데", price=21000, feature_json={"product_type": "파운데이션"}),
         **_메타("모름", price=None, feature_json={"product_type": "쿠션"}),
         **_메타("쿠션", price=25000, feature_json={"product_type": "쿠션"})},
    )
    나옴 = await 노드.retrieve(_재정렬_요청(19000))
    assert [후보["product_id"] for 후보 in 나옴["candidates"]] == ["쿠션"]


@pytest.mark.asyncio
async def test_새로_찾은_예산_안_상품은_채운_것으로_세지_않는다(대역, monkeypatch):
    monkeypatch.setattr(노드, "채울_수", 2)
    쿠션 = {"feature_json": {"product_type": "쿠션"}}
    대역(
        {("더 저렴한 걸로 쿠션 제품.", "base"): _찾은(("새_안", 0.9), ("밖", 0.8))},
        {**_메타("이전", price=18000, **쿠션), **_메타("새_안", price=15000, **쿠션),
         **_메타("밖", price=30000, **쿠션)},
    )
    나옴 = await 노드.retrieve(_재정렬_요청(19000, "이전"))
    assert [(후보["product_id"], 후보.get("over_budget")) for 후보 in 나옴["candidates"]] == [
        ("이전", None), ("새_안", None),
    ]
    assert 나옴["budget_overflow"] is None


@pytest.mark.asyncio
async def test_재정렬은_이전에_단_예산_밖_표시를_지우고_다시_판단한다(대역, monkeypatch):
    monkeypatch.setattr(노드, "채울_수", 1)
    monkeypatch.setattr(노드, "재검색_기준", 0)
    대역(메타=_메타("p1", price=20000))
    요청 = _재정렬_요청(30000)
    요청["query_spec"]["features"] = {}
    요청["candidates"] = [{"product_id": "p1", "source": "retrieve", "similarity": 0.9,
                          "over_budget": True}]
    나옴 = await 노드.retrieve(요청)
    assert 나옴["candidates"] == [{"product_id": "p1", "source": "rerank", "similarity": 0.9}]
    assert 나옴["budget_overflow"] is None


def _제외_재정렬(이전_ids, 상한=30000):
    """예산을 낮추고 제외 성분을 더한 조건 수정. 이전 후보는 유사도가 높은 순이다."""
    return {
        "scenario": "S7_REFINE", "refine_mode": "RERANK", "raw_query": "향료 없는 걸로",
        "query_spec": {"request_type": "REFINE", "category": "base", "budget": {"max": 상한},
                       "exclude_ingredients": ["향료"]},
        "candidates": [{"product_id": pid, "source": "retrieve", "similarity": 0.9 - i / 100}
                       for i, pid in enumerate(이전_ids)],
    }


_재검색_문장 = ("향료 없는 걸로", "base")


def _성분_두기(monkeypatch, 표: dict[str, list[str]]):
    """상품마다 성분을 정해 둔다. 표에 없는 상품은 성분이 없다."""
    async def load_product_ingredients(ids):
        return {pid: 표.get(pid, []) for pid in ids}

    import services
    모듈 = types.SimpleNamespace(load_product_ingredients=load_product_ingredients)
    monkeypatch.setitem(sys.modules, "services.ingredient_store", 모듈)
    monkeypatch.setattr(services, "ingredient_store", 모듈, raising=False)


@pytest.mark.asyncio
async def test_재정렬에서_후보가_모자라면_새로_찾아_합치고_이전_후보를_앞에_둔다(대역, monkeypatch):
    monkeypatch.setattr(노드, "채울_수", 0)
    이전 = [f"이전{i}" for i in range(8)]
    _성분_두기(monkeypatch, {f"이전{i}": ["향료"] for i in range(4)})  # 이전 후보 넷이 빠져 넷이 남는다
    기록 = 대역(
        {_재검색_문장: _찾은(("이전5", 0.95), ("새1", 0.86), ("새2", 0.8), ("새3", 0.5))},
        _메타(*이전, "새1", "새2", "새3"),
    )
    나옴 = await 노드.retrieve(_제외_재정렬(이전))

    assert 기록["검색"] == [(*_재검색_문장, 노드.기본_검색_수)]
    아이디 = [후보["product_id"] for 후보 in 나옴["candidates"]]
    assert 아이디 == ["이전4", "이전5", "이전6", "이전7", "새1", "새2", "새3"]
    assert len(set(아이디)) == len(아이디)  # 이전 후보를 다시 찾아도 한 번만 넣는다
    출처 = {후보["product_id"]: (후보["source"], 후보["similarity"]) for 후보 in 나옴["candidates"]}
    assert 출처["이전4"] == ("rerank", 0.86)  # 가산은 정렬에만 쓰고 유사도는 그대로 둔다
    assert 출처["새1"] == ("retrieve", 0.86)
    assert 나옴["refine_fallback"] is True


@pytest.mark.asyncio
async def test_새_후보가_많고_유사도가_높아도_이전_후보는_자리를_지킨다(대역, monkeypatch):
    monkeypatch.setattr(노드, "채울_수", 0)
    이전 = [f"이전{i}" for i in range(8)]
    _성분_두기(monkeypatch, {f"이전{i}": ["향료"] for i in range(4)})
    새로 = [f"새{i}" for i in range(노드.기본_남길_수)]
    대역({_재검색_문장: _찾은(*((pid, 0.95) for pid in 새로))}, _메타(*이전, *새로))
    나옴 = await 노드.retrieve(_제외_재정렬(이전))

    아이디 = [후보["product_id"] for 후보 in 나옴["candidates"]]
    assert len(아이디) == 노드.기본_남길_수
    assert 아이디[:4] == ["이전4", "이전5", "이전6", "이전7"]
    assert 아이디[4:] == 새로[: 노드.기본_남길_수 - 4]


@pytest.mark.asyncio
async def test_재정렬에서_후보가_충분하면_새로_찾지_않는다(대역, monkeypatch):
    monkeypatch.setattr(노드, "채울_수", 0)
    이전 = [f"이전{i}" for i in range(14)]
    _성분_두기(monkeypatch, {"이전0": ["향료"], "이전1": ["향료"]})  # 열둘이 남는다
    기록 = 대역(메타=_메타(*이전))
    나옴 = await 노드.retrieve(_제외_재정렬(이전))
    assert 기록["검색"] == []
    assert len(나옴["candidates"]) == 12
    assert 나옴["refine_fallback"] is False


@pytest.mark.asyncio
async def test_새로_찾은_후보도_예산과_제외_성분을_지킨다(대역, monkeypatch):
    monkeypatch.setattr(노드, "채울_수", 0)
    _성분_두기(monkeypatch, {"향료_든": ["향료"]})
    대역(
        {_재검색_문장: _찾은(("비싼", 0.9), ("향료_든", 0.85), ("맞는", 0.8))},
        {**_메타("이전"), **_메타("비싼", price=40000), **_메타("향료_든"), **_메타("맞는")},
    )
    나옴 = await 노드.retrieve(_제외_재정렬(["이전"]))
    assert [후보["product_id"] for 후보 in 나옴["candidates"]] == ["이전", "맞는"]


@pytest.mark.asyncio
async def test_새_후보까지_모자라면_그다음에_예산_밖으로_채운다(대역, monkeypatch):
    """재검색으로 예산 안 후보가 생기면 그만큼 예산 밖 상품을 덜 채운다."""
    monkeypatch.setattr(노드, "채울_수", 3)
    쿠션 = {"feature_json": {"product_type": "쿠션"}}
    기록 = 대역(
        {("더 저렴한 걸로 쿠션 제품.", "base"): _찾은(("새_안", 0.9), ("밖", 0.8), ("더_밖", 0.7))},
        {**_메타("이전", price=18000, **쿠션), **_메타("새_안", price=15000, **쿠션),
         **_메타("밖", price=30000, **쿠션), **_메타("더_밖", price=35000, **쿠션)},
    )
    나옴 = await 노드.retrieve(_재정렬_요청(19000, "이전"))
    assert [검색[2] for 검색 in 기록["검색"]] == [노드.기본_검색_수, 노드.채울_검색_수]
    assert [(후보["product_id"], 후보.get("over_budget")) for 후보 in 나옴["candidates"]] == [
        ("이전", None), ("새_안", None), ("밖", True),
    ]
    assert 나옴["refine_fallback"] is True
    assert 나옴["budget_overflow"] == {"budget_max": 19000, "within": 2, "filled": 1}


@pytest.mark.asyncio
async def test_조건_탐색은_예산을_지킨_후보가_적어도_채우지_않는다(대역):
    기록 = 대역({("쿠션", "base"): _찾은(("p1", 0.9))}, _메타("p1", price=40000))
    나옴 = await 노드.retrieve({
        "scenario": "S2_SEARCH", "raw_query": "쿠션",
        "query_spec": {"request_type": "SEARCH", "category": "base", "budget": {"max": 30000}},
    })
    assert 나옴["candidates"] == []
    assert len(기록["검색"]) == 1


@pytest.mark.asyncio
async def test_조건_수정이어도_다시_찾기면_새로_찾는다(대역):
    기록 = 대역()
    await 노드.retrieve({
        "scenario": "S7_REFINE", "refine_mode": "RESEARCH", "raw_query": "무향 쿠션",
        "query_spec": {"request_type": "REFINE"},
        "candidates": [{"product_id": "p1", "source": "retrieve", "similarity": 0.9}],
    })
    assert len(기록["검색"]) == 1


@pytest.mark.asyncio
async def test_예산_세트는_칸마다_찾고_칸을_표시한다(대역):
    기록 = 대역({
        ("토너 토너", "skincare"): _찾은(("t1", 0.9), ("t2", 0.8)),
        ("크림 크림", "skincare"): _찾은(("c1", 0.7), ("t1", 0.6)),
    }, {**_메타("t1", "t2", feature_json={"product_type": "토너"}),
        **_메타("c1", feature_json={"product_type": "크림"})})
    나옴 = await 노드.retrieve({
        "scenario": "S6_BUNDLE", "raw_query": "10만원으로 스킨케어 세트",
        "query_spec": {"request_type": "BUNDLE", "budget": {"total": 100000}},
        "budget_plan": [
            {"slot_key": "toner", "label": "토너", "category": "skincare",
             "product_type": "토너", "amount": 30000},
            {"slot_key": "cream", "label": "크림", "category": "skincare",
             "product_type": "크림", "amount": 50000},
        ],
    })
    assert [c[2] for c in 기록["검색"]] == [노드.칸_검색_수, 노드.칸_검색_수]
    # 크림 칸에 걸린 토너(t1)는 칸의 제품 종류가 달라 빠진다
    assert [(c["product_id"], c["slot_key"]) for c in 나옴["candidates"]] == [
        ("t1", "toner"), ("t2", "toner"), ("c1", "cream")]
    assert 나옴["intent_vector"] == ["10만원으로 스킨케어 세트"]


@pytest.mark.asyncio
async def test_홈은_덮이지_않은_기능마다_찾는다(대역):
    기록 = 대역({
        ("선크림 제품", "sun"): _찾은(("s1", 0.9)),
    }, _메타("s1"))
    필요 = [
        {"key": "UV_PROTECT", "label": "자외선 차단", "category": "sun",
         "features": {}, "conditions": ["선크림 제품"]},
        {"key": "HYDRATION", "label": "보습", "category": "skincare",
         "features": {}, "conditions": ["보습 크림"]},
    ]
    나옴 = await 노드.retrieve({
        "scenario": "HOME_ENV", "user_id": "u1",
        "env_summary": {"needs": 필요},
        "env_conditions": [{"key": "UV_PROTECT", "covered": False},
                           {"key": "HYDRATION", "covered": True}],
    })
    assert 기록["검색"] == [("선크림 제품", "sun", 노드.홈_검색_수)]
    assert 나옴["candidates"] == [{"product_id": "s1", "source": "env:UV_PROTECT",
                                   "similarity": 0.9, "env_keys": ["UV_PROTECT"]}]
    assert 나옴["intent_vector"] == ["자외선 차단"]


@pytest.mark.asyncio
async def test_홈에서_두_기능이_같은_상품을_찾으면_한_번만_넣고_기능은_모두_남긴다(대역):
    """먼저 찾은 기능만 남기면 나중 기능의 카드가 그 상품을 받지 못한다."""
    대역({
        ("보습 크림", "skincare"): _찾은(("a", 0.9), ("p", 0.7)),
        ("커버 크림", "skincare"): _찾은(("p", 0.8)),
    }, _메타("a", "p"))
    필요 = [
        {"key": "DRY", "label": "보습", "category": "skincare", "features": {},
         "conditions": ["보습 크림"]},
        {"key": "COVER", "label": "커버", "category": "skincare", "features": {},
         "conditions": ["커버 크림"]},
    ]
    나옴 = await 노드.retrieve({
        "scenario": "HOME_ENV", "user_id": "u1", "env_summary": {"needs": 필요},
        "env_conditions": [{"key": "DRY", "covered": False}, {"key": "COVER", "covered": False}],
    })
    assert [(c["product_id"], c["source"], c["env_keys"]) for c in 나옴["candidates"]] == [
        ("a", "env:DRY", ["DRY"]), ("p", "env:DRY", ["DRY", "COVER"]),
    ]


@pytest.mark.asyncio
async def test_홈에서_모두_덮였으면_빈_후보다(대역):
    기록 = 대역()
    나옴 = await 노드.retrieve({
        "scenario": "HOME_ENV",
        "env_summary": {"needs": [{"key": "UV_PROTECT", "conditions": ["선크림"]}]},
        "env_conditions": [{"key": "UV_PROTECT", "covered": True}],
    })
    assert 나옴 == {"candidates": [], "intent_vector": None, "history_vector": None}
    assert 기록["검색"] == []


@pytest.fixture
def 성분_부품(monkeypatch):
    async def load_product_ingredients(ids):
        return {"p1": ["레티놀"], "p2": []}

    import services
    모듈 = types.SimpleNamespace(load_product_ingredients=load_product_ingredients)
    monkeypatch.setitem(sys.modules, "services.ingredient_store", 모듈)
    monkeypatch.setattr(services, "ingredient_store", 모듈, raising=False)


@pytest.mark.asyncio
async def test_제외_성분이_든_후보를_뺀다(대역, 성분_부품):
    대역({("쿠션", None): _찾은(("p1", 0.9), ("p2", 0.8))}, _메타("p1", "p2"))
    나옴 = await 노드.retrieve({
        "scenario": "S2_SEARCH", "raw_query": "쿠션",
        "query_spec": {"request_type": "SEARCH", "exclude_ingredients": ["레티놀"]},
    })
    assert [c["product_id"] for c in 나옴["candidates"]] == ["p2"]


@pytest.mark.asyncio
async def test_성분_부품이_없으면_제외_성분은_건너뛴다(대역, monkeypatch):
    monkeypatch.setitem(sys.modules, "services.ingredient_store", None)
    대역({("쿠션", None): _찾은(("p1", 0.9))}, _메타("p1"))
    나옴 = await 노드.retrieve({
        "scenario": "S2_SEARCH", "raw_query": "쿠션",
        "query_spec": {"request_type": "SEARCH", "exclude_ingredients": ["레티놀"]},
    })
    assert [c["product_id"] for c in 나옴["candidates"]] == ["p1"]


# 브랜드

def _브랜드_질의(**더):
    return {
        "scenario": "S2_SEARCH", "raw_query": "닥터지 크림", "user_id": "u1",
        "query_spec": {"request_type": "SEARCH", "category": "skincare", "brand": "DR.G", **더},
    }


@pytest.mark.asyncio
async def test_브랜드를_말하면_넓게_찾아_그_브랜드_상품만_남긴다(대역):
    메타 = {**_메타("p1", "p3", brand="HERA"), **_메타("p2", brand="DR.G")}
    기록 = 대역({("닥터지 크림", "skincare"): _찾은(("p1", 0.9), ("p2", 0.8), ("p3", 0.7))}, 메타)

    나옴 = await 노드.retrieve(_브랜드_질의())

    assert 기록["검색"] == [("닥터지 크림", "skincare", 노드.브랜드_검색_수)]
    assert [후보["product_id"] for 후보 in 나옴["candidates"]] == ["p2"]
    assert "brand_fallback" not in 나옴 and "query_spec" not in 나옴


@pytest.mark.asyncio
async def test_그_브랜드에_맞는_상품이_없으면_브랜드를_빼고_다시_찾는다(대역):
    메타 = _메타("p1", "p2", brand="HERA")
    기록 = 대역({("닥터지 크림", "skincare"): _찾은(("p1", 0.9), ("p2", 0.8))}, 메타)

    나옴 = await 노드.retrieve(_브랜드_질의())

    assert [개수 for _, _, 개수 in 기록["검색"]] == [노드.브랜드_검색_수, 노드.기본_검색_수]
    assert [후보["product_id"] for 후보 in 나옴["candidates"]] == ["p1", "p2"]
    # 조건 칩과 결과가 어긋나지 않게 질의에서도 브랜드를 지운다
    assert 나옴["brand_fallback"] == "DR.G"
    assert 나옴["query_spec"]["brand"] is None


@pytest.mark.asyncio
async def test_조건_수정_재정렬도_브랜드를_지킨다(대역):
    메타 = {**_메타("p1", brand="HERA"), **_메타("p2", brand="DR.G")}
    대역({}, 메타)

    나옴 = await 노드.retrieve({
        **_브랜드_질의(), "scenario": "S7_REFINE", "refine_mode": "RERANK",
        "candidates": [{"product_id": "p1", "similarity": 0.9}, {"product_id": "p2", "similarity": 0.8}],
    })

    assert [후보["product_id"] for 후보 in 나옴["candidates"]] == ["p2"]


@pytest.mark.asyncio
async def test_재정렬에서_브랜드_후보가_다_빠지면_브랜드_없이_새로_찾는다(대역, 성분_부품):
    """이전 후보는 그 브랜드 상품뿐이라 다시 걸러도 빈다."""
    메타 = {**_메타("p1", brand="DR.G"), **_메타("p2", "p3", brand="HERA")}
    기록 = 대역({("닥터지 크림", "skincare"): _찾은(("p1", 0.9), ("p2", 0.8), ("p3", 0.7))}, 메타)

    나옴 = await 노드.retrieve({
        **_브랜드_질의(exclude_ingredients=["레티놀"]),
        "scenario": "S7_REFINE", "refine_mode": "RERANK",
        "candidates": [{"product_id": "p1", "similarity": 0.9}],
    })

    assert [개수 for _, _, 개수 in 기록["검색"]] == [노드.브랜드_검색_수, 노드.기본_검색_수]
    assert [후보["product_id"] for 후보 in 나옴["candidates"]] == ["p2", "p3"]
    assert 나옴["brand_fallback"] == "DR.G"
    assert 나옴["query_spec"]["brand"] is None


@pytest.mark.asyncio
async def test_재정렬에서_다_빠져도_그_브랜드의_다른_상품이_있으면_브랜드를_지킨다(대역, 성분_부품):
    메타 = _메타("p1", "p2", brand="DR.G")
    대역({("닥터지 크림", "skincare"): _찾은(("p1", 0.9), ("p2", 0.8))}, 메타)

    나옴 = await 노드.retrieve({
        **_브랜드_질의(exclude_ingredients=["레티놀"]),
        "scenario": "S7_REFINE", "refine_mode": "RERANK",
        "candidates": [{"product_id": "p1", "similarity": 0.9}],
    })

    assert [후보["product_id"] for 후보 in 나옴["candidates"]] == ["p2"]
    assert "brand_fallback" not in 나옴


@pytest.mark.asyncio
async def test_조건_수정에서_예산_때문에만_빠졌으면_브랜드를_지키고_예산_밖으로_채운다(대역):
    """ "헤라 쿠션" 에서 "더 저렴하게" 를 누르면 상한이 헤라의 가장 싼 쿠션보다 낮아진다."""
    메타 = {**_메타("p1", brand="HERA", price=40000), **_메타("p2", brand="LUNA", price=20000),
            **_메타("p3", brand="HERA", price=47000)}
    대역({("닥터지 크림", "skincare"): _찾은(("p2", 0.9), ("p3", 0.8))}, 메타)

    나옴 = await 노드.retrieve({
        **_브랜드_질의(brand="HERA", budget={"max": 38000}),
        "scenario": "S7_REFINE", "refine_mode": "RERANK",
        "candidates": [{"product_id": "p1", "similarity": 0.9}],
    })

    assert "brand_fallback" not in 나옴
    assert [(후보["product_id"], 후보.get("over_budget")) for 후보 in 나옴["candidates"]] == [("p3", True)]


@pytest.mark.asyncio
@pytest.mark.parametrize("방식", ["RESEARCH", "RERANK"])
@pytest.mark.parametrize("빠진", [
    _메타("p1", brand="HERA", price=40000),                                        # 제외 성분이 들었다
    _메타("p2", brand="HERA", price=40000, feature_json={"product_type": "토너"}),  # 종류가 다르다
    _메타("p2", brand="HERA", price=None),                                         # 가격을 모른다
])
async def test_브랜드_상품이_예산_때문에만_빠진_것이_아니면_브랜드를_뺀다(대역, 성분_부품, 방식, 빠진):
    """예산 밖으로 채울 수도 없어, 브랜드를 지키면 결과가 빈다."""
    메타 = {**빠진, **_메타("p3", brand="LUNA", price=20000, feature_json={"product_type": "크림"})}
    찾은 = _찾은(*((pid, 0.9) for pid in 메타))
    대역({("크림", "skincare"): 찾은}, 메타, 맥락_벡터=["크림"])

    나옴 = await 노드.retrieve({
        **_브랜드_질의(brand="HERA", budget={"max": 38000}, exclude_ingredients=["레티놀"],
                       features={"product_type": "크림"}),
        "scenario": "S7_REFINE", "refine_mode": 방식, "candidates": 찾은,
    })

    assert 나옴["brand_fallback"] == "HERA"
    assert 나옴["candidates"][0]["product_id"] == "p3"


@pytest.mark.asyncio
async def test_되살린_브랜드가_예산을_넘으면_예산_안의_다른_브랜드로_찾는다(대역):
    메타 = {**_메타("p1", brand="HERA", price=40000), **_메타("p2", brand="LUNA", price=20000)}
    대역({("닥터지 크림", "skincare"): _찾은(("p1", 0.9), ("p2", 0.8))}, 메타)

    나옴 = await 노드.retrieve({
        **_브랜드_질의(brand="HERA", budget={"max": 38000}),
        "scenario": "S7_REFINE", "refine_mode": "RESEARCH", "brand_restored": True,
    })

    assert 나옴["brand_fallback"] == "HERA"
    assert 나옴["candidates"][0]["product_id"] == "p2"


@pytest.mark.asyncio
async def test_최근_검색은_이력_벡터로만_쓰고_후보를_찾는_데는_쓰지_않는다(대역):
    """매트 쿠션을 찾던 사람이 촉촉한 쿠션을 물어도 검색 문장에 매트가 섞이지 않는다."""
    기록 = 대역({("촉촉한 쿠션", "base"): _찾은(("p1", 0.9))}, _메타("p1"),
                최근=("매트 쿠션", "매트한 쿠션 추천"))
    나옴 = await 노드.retrieve({
        "scenario": "S2_SEARCH", "raw_query": "촉촉한 쿠션", "user_id": "u1", "job_id": "j9",
        "query_spec": {"request_type": "SEARCH", "category": "base", "target": "SELF"},
    })
    assert 기록["검색"] == [("촉촉한 쿠션", "base", 노드.기본_검색_수)]
    assert all("매트" not in 문장 for 문장, _ in 기록["맥락"])
    assert 기록["최근"] == [("u1", "j9")]
    assert 나옴["history_vector"] == ["매트 쿠션 매트한 쿠션 추천"]
    assert 나옴["intent_vector"] == ["촉촉한 쿠션"]


@pytest.mark.asyncio
@pytest.mark.parametrize("기준", ["OTHER", "POPULAR"])
async def test_본인_기준이_아니면_이력_벡터가_없다(대역, 기준):
    기록 = 대역(최근=("매트 쿠션",))
    나옴 = await 노드.retrieve({
        "scenario": "S2_SEARCH", "raw_query": "쿠션", "user_id": "u1",
        "query_spec": {"request_type": "SEARCH", "target": 기준},
    })
    assert 나옴["history_vector"] is None
    assert 기록["최근"] == []


@pytest.mark.asyncio
async def test_최근_검색이_없거나_사용자가_없으면_이력_벡터가_없다(대역):
    기록 = 대역()
    나옴 = await 노드.retrieve({"scenario": "S2_SEARCH", "raw_query": "쿠션", "user_id": "u1"})
    assert 나옴["history_vector"] is None and 기록["최근"] == [("u1", None)]

    기록 = 대역(최근=("매트 쿠션",))
    나옴 = await 노드.retrieve({"scenario": "S2_SEARCH", "raw_query": "쿠션"})
    assert 나옴["history_vector"] is None and 기록["최근"] == []


@pytest.mark.asyncio
async def test_재정렬도_이력_벡터를_만든다(대역):
    대역(메타=_메타("p1"), 최근=("매트 쿠션",))
    나옴 = await 노드.retrieve({
        "scenario": "S7_REFINE", "refine_mode": "RERANK", "raw_query": "더 촉촉하게",
        "user_id": "u1", "query_spec": {"request_type": "REFINE"},
        "candidates": [{"product_id": "p1", "source": "retrieve", "similarity": 0.9}],
    })
    assert 나옴["history_vector"] == ["매트 쿠션"]


@pytest.mark.asyncio
async def test_예산_세트와_홈은_이력_벡터를_쓰지_않는다(대역):
    기록 = 대역(최근=("매트 쿠션",))
    칸 = await 노드.retrieve({
        "scenario": "S6_BUNDLE", "raw_query": "5만원 세트", "user_id": "u1",
        "budget_plan": [{"slot_key": "a", "category": "base", "product_type": "쿠션"}],
    })
    홈 = await 노드.retrieve({"scenario": "HOME_ENV", "user_id": "u1"})
    assert 칸["history_vector"] is None and 홈["history_vector"] is None
    assert 기록["최근"] == []
