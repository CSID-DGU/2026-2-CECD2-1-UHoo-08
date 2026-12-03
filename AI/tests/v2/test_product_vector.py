"""처음 등록된 상품도 바로 평가할 때 대체 상품을 찾을 수 있어야 한다. 모델과 DB 는 부르지 않는다."""
import sys
import types
from unittest.mock import MagicMock

import pytest

from services import product_vector

_특징 = {"finish": "매트", "skin_type": "지성"}


@pytest.fixture
def 대역(monkeypatch):
    def 세우기(있는=(), 저장_오류=None, 조회_오류=None):
        표 = MagicMock()
        조회 = 표.select.return_value.eq.return_value.limit.return_value.execute
        조회.return_value.data = list(있는)
        조회.side_effect = 조회_오류
        표.upsert.return_value.execute.side_effect = 저장_오류
        sb = MagicMock()
        sb.table.return_value = 표
        emb = MagicMock(model_version="v1")
        emb.embed.return_value = [0.1]
        import db
        import services
        for 묶음, 이름, 모듈 in (
            (db, "supabase_client", types.SimpleNamespace(get_supabase=lambda: sb)),
            (services, "embedding_service",
             types.SimpleNamespace(EmbeddingService=types.SimpleNamespace(get=lambda: emb))),
        ):
            monkeypatch.setitem(sys.modules, f"{묶음.__name__}.{이름}", 모듈)
            monkeypatch.setattr(묶음, 이름, 모듈, raising=False)
        return 표, emb

    return 세우기


@pytest.mark.asyncio
async def test_벡터가_없으면_저장된_특징으로_만들어_저장한다(대역):
    표, emb = 대역()
    await product_vector.ensure("p1", "base", _특징)
    assert "매트" in emb.embed.call_args.args[0]
    assert 표.upsert.call_args.args[0] == {"product_id": "p1", "feature_vec": [0.1], "model_version": "v1"}


@pytest.mark.asyncio
async def test_먼저_저장된_벡터를_덮어쓰지_않는다(대역):
    표, _ = 대역()
    await product_vector.ensure("p1", "base", _특징)
    assert 표.upsert.call_args.kwargs == {"on_conflict": "product_id", "ignore_duplicates": True}


@pytest.mark.asyncio
async def test_벡터가_있으면_다시_만들지_않는다(대역):
    표, emb = 대역(있는=[{"product_id": "p1"}])
    await product_vector.ensure("p1", "base", _특징)
    emb.embed.assert_not_called()
    표.upsert.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.parametrize("카테고리, 특징", [("base", {}), ("base", None), (None, _특징), ("base", {"모름": 1}), ("없는 값", _특징)])
async def test_특징_문장을_만들_수_없으면_저장하지_않는다(대역, 카테고리, 특징):
    표, _ = 대역()
    await product_vector.ensure("p1", 카테고리, 특징)
    표.upsert.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.parametrize("오류", ["저장_오류", "조회_오류"])
async def test_실패해도_평가를_막지_않는다(대역, 오류):
    대역(**{오류: RuntimeError("실패")})
    await product_vector.ensure("p1", "base", _특징)
