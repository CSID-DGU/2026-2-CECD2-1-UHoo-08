"""조건 탐색(S2) 경로를 처음부터 끝까지 돌린다.

노드마다 따로 테스트해도 노드 사이에 주고받는 상태의 모양이 어긋나면 경로는 깨진다.
retrieve, prefilter, score, collaborative, compose, guard 를 실제 코드로 돌리고, 바깥에
나가는 것(임베딩, DB, LLM)만 가짜로 둔다. 보유 제품 단계(B)는 아직 없어 그대로 흘러간다.
"""
import json
import sys
import types
from pathlib import Path

import pytest

from contracts.result import RecommendationResult
from graph.builder import run_scenario

_BE_예시 = Path(__file__).resolve().parents[3] / "BE/src/test/resources/ai-results/S2_SEARCH.json"

_상품 = {
    "p1": {"name": "베어 워터 쿠션", "brand": "ROMAND", "category": "base",
           "original_price": 32000, "lowest_price": 28000, "average_score": 4.6, "review_count": 120,
           "feature_json": {"product_type": "쿠션", "finish": "매트", "skin_type": "지성"}},
    "p2": {"name": "매트 핏 쿠션", "brand": "CLIO", "category": "base",
           "original_price": 25000, "lowest_price": 25000, "average_score": 4.1, "review_count": 40,
           "feature_json": {"product_type": "쿠션", "finish": "글로우", "skin_type": "건성"}},
    "p3": {"name": "롱웨어 파운데이션", "brand": "ESTEE", "category": "base",
           "original_price": 29000, "lowest_price": 29000, "average_score": 4.8, "review_count": 900,
           "feature_json": {"product_type": "파운데이션", "finish": "매트"}},
    "p4": {"name": "럭셔리 쿠션", "brand": "SULWHASOO", "category": "base",
           "original_price": 60000, "lowest_price": 58000, "average_score": 4.7, "review_count": 300,
           "feature_json": {"product_type": "쿠션"}},
    "o1": {"name": "네오 쿠션 21N", "brand": "LANEIGE", "category": "base",
           "original_price": 30000, "lowest_price": 27000, "average_score": 4.5, "review_count": 500,
           "feature_json": {"product_type": "쿠션", "finish": "매트"}},
    "c1": {"name": "세미매트 쿠션", "brand": "HERA", "category": "base",
           "original_price": 45000, "lowest_price": 45000, "average_score": 4.4, "review_count": 80,
           "feature_json": {"product_type": "쿠션"}},
    "s1": {"name": "수분 선크림", "brand": "ROUNDLAB", "category": "sun",
           "original_price": 25000, "lowest_price": 18000, "average_score": 4.7, "review_count": 700,
           "feature_json": {"product_type": "선크림", "skin_type": "지성"}},
    "s2": {"name": "톤업 선크림", "brand": "BEYOND", "category": "sun",
           "original_price": 22000, "lowest_price": 20000, "average_score": 4.3, "review_count": 90,
           "feature_json": {"product_type": "선크림", "skin_type": "건성"}},
}
# 카테고리마다 검색이 찾는 상품과 유사도
_검색_결과 = {
    "base": (("p1", 0.92), ("o1", 0.90), ("p2", 0.85), ("p3", 0.80), ("p4", 0.75)),
    "sun": (("s1", 0.90), ("s2", 0.80)),
}


def _가짜_모듈(monkeypatch, 이름: str, **함수):
    모듈 = types.SimpleNamespace(**함수)
    부모_이름, _, 끝 = 이름.rpartition(".")
    부모 = sys.modules.get(부모_이름) or __import__(부모_이름)
    monkeypatch.setitem(sys.modules, 이름, 모듈)
    monkeypatch.setattr(부모, 끝, 모듈, raising=False)
    return 모듈


@pytest.fixture
def 바깥(monkeypatch):
    """임베딩, DB, LLM 을 가짜로 둔다. 부른 것을 남긴다."""
    기록: dict = {"LLM": [], "검색": []}

    class 임베딩:
        @classmethod
        def get(cls):
            return cls()

        def embed(self, text):
            return [0.1, 0.2]

    def match_products(vec, category, count, exclude_ids=None):
        기록["검색"].append((category, count))
        return [{"product_id": pid, "similarity": s} for pid, s in _검색_결과[category]]

    def match_reviews(vec, pid, count):
        return [{"review_id": "r", "review_text": "", "similarity": 0.8 if pid == "p1" else 0.6}]

    def match_user_contexts(user_id, vec, category, count):
        return []

    def get_products_full(ids):
        return {pid: {"product_id": pid, "image_url": None, **_상품[pid]} for pid in ids if pid in _상품}

    async def run_collaborative(user_id, skin_type, personal_color, exclude_ids=None, top_k=5):
        return [types.SimpleNamespace(id="c1", satisfaction_percent=70)]

    class LLM:
        def __init__(self, role):
            self.role = role

        async def chat_json(self, system, user, **_):
            기록["LLM"].append(self.role)
            if self.role == "compose":
                return {"p1": "지성 피부에 맞고 원하신 매트한 마무리예요"}
            return {"review": 1.2}

    _가짜_모듈(monkeypatch, "services.embedding_service", EmbeddingService=임베딩)
    _가짜_모듈(monkeypatch, "db.vector_search", match_products=match_products,
               match_reviews=match_reviews, match_user_contexts=match_user_contexts)
    _가짜_모듈(monkeypatch, "db.product_reader", get_products_full=get_products_full)
    _가짜_모듈(monkeypatch, "db.trend_reader", get_trending_product_ids=lambda: {"p2"})
    from services import job_store

    async def recent_queries(user_id, **_):
        return []

    monkeypatch.setattr(job_store, "recent_queries", recent_queries)
    _가짜_모듈(monkeypatch, "agents.collaborative_agent", run_collaborative=run_collaborative)
    _가짜_모듈(monkeypatch, "services.llm",
               LLMRole=types.SimpleNamespace(WEIGHT="weight", COMPOSE="compose"),
               get_llm=lambda role: LLM(role))
    # 보유 제품은 o1(네오 쿠션) 하나다
    _가짜_모듈(monkeypatch, "db.user_product_reader", get_owned_user_products=lambda user_id: [
        {"id": "up1", "product_id": "o1", "usage_type": "USING"},
    ])

    # 성분은 비워 둔다. 충돌 판정은 test_prefilter_node 가 본다
    async def load_product_ingredients(ids):
        return {pid: [] for pid in ids}

    async def canonicalize(raw):
        return {k: [] for k in raw}

    async def load_rules():
        return []

    _가짜_모듈(monkeypatch, "services.ingredient_store",
               raw_ingredients=lambda f: [], canonicalize=canonicalize,
               load_product_ingredients=load_product_ingredients, load_rules=load_rules)
    return 기록


def _처음_상태():
    return {
        "job_id": "j1", "user_id": "u1", "basis": "SELF",
        "raw_query": "여름 가벼운 매트 쿠션 3만원 이하",
        "query_spec": {
            "request_type": "SEARCH", "category": "base", "target": "SELF",
            "features": {"product_type": "쿠션", "finish": "매트"},
            "conditions": ["여름"], "budget": {"max": 30000},
        },
        "user_profile": {"skin_type": "OILY", "personal_color": "SPRING_WARM", "skin_concerns": []},
        "weight_prior": None,
    }


@pytest.mark.asyncio
async def test_조건_탐색_경로가_끝까지_돌아_계약을_지키는_결과를_만든다(바깥):
    상태 = await run_scenario("S2_SEARCH", _처음_상태())
    결과 = 상태["result"]

    # 모든 단계를 실제 노드로 지난다
    assert 상태["trace"] == [
        "retrieve", "inventory", "prefilter", "score", "collaborative", "compose", "guard",
    ]
    RecommendationResult.model_validate(결과)
    예시 = json.loads(_BE_예시.read_text())
    assert set(결과) == set(예시)

    # 파운데이션(p3)은 제품 종류가, 럭셔리 쿠션(p4)은 예산이 맞지 않아 빠진다
    # 이미 쓰는 쿠션(o1)은 제외 목록으로 간다
    assert [i["productId"] for i in 결과["items"]] == ["p1", "p2"]
    assert [(e["productId"], e["reason"]) for e in 결과["excluded"]] == [("o1", "OWNED")]
    assert 결과["excluded"][0]["name"] == "네오 쿠션 21N"

    첫_카드 = 결과["items"][0]
    assert 첫_카드["name"] == "베어 워터 쿠션" and 첫_카드["price"] == 28000
    assert 첫_카드["reason"] == "지성 피부에 맞고 원하신 매트한 마무리예요"
    assert {b["key"] for b in 첫_카드["breakdown"]} >= {"budget_fit", "review", "query_fit"}
    # 이유를 받지 못한 카드는 규칙 문장이다
    assert 결과["items"][1]["reason"].endswith("점수가 높아요")
    assert [b["type"] for b in 결과["items"][1]["badges"]] == ["TREND"]

    assert [s["productId"] for s in 결과["similarUserProducts"]] == ["c1"]
    assert 결과["query"]["conditions"] == ["쿠션", "매트", "여름"]
    assert 결과["query"]["budgetMax"] == 30000

    # 가중치 보정과 이유 문장, LLM 은 두 번만 부른다
    assert sorted(바깥["LLM"]) == ["compose", "weight"]
    assert 바깥["검색"] == [("base", 60)]


def _날씨(**값) -> list[dict]:
    return [{"sample_count": 24, "humidity_avg": 55, "temp_avg": 20, "temp_max": 24,
             "uv_max": 3, "pm10_avg": 30, "pm25_avg": 15, **값} for _ in range(28)]


async def _환경_검색(monkeypatch, 날씨):
    """요즘 날씨에 맞는 선크림을 찾는다. 관측값에서 필요한 기능을 정하는 일도 실제 코드가 한다."""
    _가짜_모듈(monkeypatch, "db.env_reader", get_env_daily=lambda *_: 날씨)
    처음 = _처음_상태()
    처음["raw_query"] = "요즘 날씨에 맞는 선크림 추천해줘"
    처음["query_spec"] = {"request_type": "SEARCH", "category": "sun", "target": "SELF",
                        "features": {"product_type": "선크림"}, "conditions": [], "use_env": True}
    처음["user_profile"]["region"] = "서울"
    return await run_scenario("S2_SEARCH", 처음)


@pytest.mark.asyncio
async def test_환경을_묻는_검색은_환경_점수와_배지까지_이어진다(바깥, monkeypatch):
    상태 = await _환경_검색(monkeypatch, _날씨(uv_max=8))
    assert "env_history" in 상태["trace"]
    assert [n["key"] for n in 상태["env_summary"]["needs"]] == ["UV_PROTECT"]

    카드들 = 상태["result"]["items"]
    assert {i["productId"] for i in 카드들} == {"s1", "s2"}
    for 카드 in 카드들:
        assert {b["key"]: b["score"] for b in 카드["breakdown"]}["env_fit"] == 100
        assert [b["text"] for b in 카드["badges"] if b["type"] == "ENV"] == ["자외선이 강한 날이 많았어요"]


@pytest.mark.asyncio
async def test_찾는_상품과_관계없는_날씨면_환경_점수와_배지가_없다(바깥, monkeypatch):
    """추운 날씨에는 보습이 필요하다. 선크림의 순위를 그 이유로 바꾸지 않는다."""
    상태 = await _환경_검색(monkeypatch, _날씨(temp_avg=0, temp_max=4, uv_max=2))
    assert "MOISTURE" in [n["key"] for n in 상태["env_summary"]["needs"]]

    카드들 = 상태["result"]["items"]
    assert 카드들
    for 카드 in 카드들:
        assert "env_fit" not in {b["key"] for b in 카드["breakdown"]}
        assert "ENV" not in {b["type"] for b in 카드["badges"]}
