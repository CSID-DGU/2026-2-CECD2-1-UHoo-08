"""리뷰 검색 결과에 감성이 함께 담기는지. DB 는 부르지 않는다."""
import importlib
import sys
import types
from unittest.mock import MagicMock

import pytest


@pytest.fixture
def 리뷰_검색(monkeypatch):
    """DB 가 돌려줄 행을 받아, 그 행으로 match_reviews 를 부르는 함수를 준다."""
    def 세우기(행들):
        sb = MagicMock()
        sb.rpc.return_value.execute.return_value.data = 행들
        import db
        가짜 = types.SimpleNamespace(get_supabase=lambda: sb)
        monkeypatch.setitem(sys.modules, "db.supabase_client", 가짜)
        monkeypatch.setattr(db, "supabase_client", 가짜, raising=False)
        # 가짜 연결로 다시 불러온 모듈이 다른 테스트에 남지 않게, 원래 것을 기록해 둔다.
        monkeypatch.delitem(sys.modules, "db.vector_search", raising=False)
        monkeypatch.setattr(db, "vector_search", None, raising=False)
        vector_search = importlib.import_module("db.vector_search")
        return vector_search.match_reviews([0.1], "p1", 10)

    return 세우기


def test_감성을_돌려주면_그대로_담는다(리뷰_검색):
    결과 = 리뷰_검색([
        {"review_id": "r1", "review_text": "촉촉해요", "similarity": 0.7, "sentiment": 1},
        {"review_id": "r2", "review_text": "아직 안 써 봤어요", "similarity": 0.6, "sentiment": None},
    ])
    assert [r["sentiment"] for r in 결과] == [1, None]


def test_감성_칸이_없는_옛_DB_면_분류_전으로_채운다(리뷰_검색):
    결과 = 리뷰_검색([{"review_id": "r1", "review_text": "촉촉해요", "similarity": 0.7}])
    assert 결과 == [{"review_id": "r1", "review_text": "촉촉해요", "similarity": 0.7, "sentiment": None}]


def test_결과가_없으면_빈_목록(리뷰_검색):
    assert 리뷰_검색(None) == []
