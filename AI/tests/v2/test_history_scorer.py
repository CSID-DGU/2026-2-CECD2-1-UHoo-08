"""최근 관심사 점수가 지켜야 할 성질.

최근 검색이 없으면 따지지 않는다(None). 유사도 절댓값은 좁게 몰려 있어 후보 안에서
펴야 차이가 난다. DB 는 부르지 않는다.
"""
import importlib
import sys
import types
from unittest.mock import MagicMock

import pytest

from contracts.query_spec import QuerySpec, RequestType
from contracts.score import SCORE_LABELS, ScoreContext
from scorers import history as 항목


def _맥락(history_vector=None) -> ScoreContext:
    return ScoreContext(
        job_id="j1", user_id="u1",
        query_spec=QuerySpec(request_type=RequestType.SEARCH),
        history_vector=history_vector,
    )


@pytest.fixture
def 상품_벡터(monkeypatch):
    def 세우기(벡터들: dict):
        기록: list = []

        def get_product_vectors(ids):
            기록.append(list(ids))
            return {pid: v for pid, v in 벡터들.items() if pid in ids}

        모듈 = types.SimpleNamespace(get_product_vectors=get_product_vectors)
        import db
        monkeypatch.setitem(sys.modules, "db.vector_search", 모듈)
        monkeypatch.setattr(db, "vector_search", 모듈, raising=False)
        return 기록

    return 세우기


def _상품(*ids):
    return [{"product_id": pid} for pid in ids]


def test_이름이_최근_관심사다():
    assert SCORE_LABELS["history"] == "최근 관심사"


@pytest.mark.asyncio
async def test_최근_검색이_없으면_모두_None이고_DB를_부르지_않는다(상품_벡터):
    기록 = 상품_벡터({"p1": [1.0, 0.0]})
    assert await 항목.history(_상품("p1", "p2"), _맥락()) == {"p1": None, "p2": None}
    assert 기록 == []


@pytest.mark.asyncio
async def test_후보_안에서_가장_가까운_것을_100_먼_것을_0으로_편다(상품_벡터):
    상품_벡터({
        "가까움": [1.0, 0.0],
        "중간": [1.0, 1.0],
        "멂": [0.0, 1.0],
    })
    결과 = await 항목.history(_상품("가까움", "중간", "멂", "벡터없음"), _맥락([1.0, 0.0]))
    assert 결과["가까움"] == 100.0 and 결과["멂"] == 0.0
    assert 0 < 결과["중간"] < 100
    assert 결과["벡터없음"] is None


@pytest.mark.asyncio
async def test_모두_같은_유사도면_50이다(상품_벡터):
    상품_벡터({"p1": [1.0, 0.0], "p2": [2.0, 0.0]})
    assert await 항목.history(_상품("p1", "p2"), _맥락([1.0, 0.0])) == {"p1": 50.0, "p2": 50.0}


def test_코사인은_길이가_다르거나_0_벡터면_None이다():
    assert 항목.코사인([1.0], [1.0, 0.0]) is None
    assert 항목.코사인([0.0, 0.0], [1.0, 0.0]) is None
    assert 항목.코사인([1.0, 0.0], [1.0, 0.0]) == pytest.approx(1.0)


def test_상품_벡터는_문자열로_와도_float_목록으로_바꾼다(monkeypatch):
    sb = MagicMock()
    sb.table.return_value.select.return_value.in_.return_value.execute.return_value.data = [
        {"product_id": "p1", "feature_vec": "[0.5,-0.25]"},
        {"product_id": "p2", "feature_vec": [1, 2]},
        {"product_id": "p3", "feature_vec": None},
    ]
    import db
    가짜 = types.SimpleNamespace(get_supabase=lambda: sb)
    monkeypatch.setitem(sys.modules, "db.supabase_client", 가짜)
    monkeypatch.setattr(db, "supabase_client", 가짜, raising=False)
    monkeypatch.delitem(sys.modules, "db.vector_search", raising=False)
    monkeypatch.setattr(db, "vector_search", None, raising=False)
    vector_search = importlib.import_module("db.vector_search")

    assert vector_search.get_product_vectors(["p1", "p2", "p3"]) == {
        "p1": [0.5, -0.25], "p2": [1.0, 2.0],
    }
    assert vector_search.get_product_vectors([]) == {}
