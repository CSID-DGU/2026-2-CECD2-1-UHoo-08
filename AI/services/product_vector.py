"""상품 평가에 쓸 기준 상품의 특징 벡터를 준비한다.

처음 등록된 상품은 인식 응답을 보낸 뒤에 벡터를 저장한다. 바로 평가하면 아직 벡터가 없어
대체 상품을 찾지 못하므로, 없을 때만 이미 저장된 특징으로 만들어 저장한다.

임베딩, DB 모듈은 함수 안에서 가져온다. 최상단에서 가져오면 키와 모델 없이는 이 모듈을
불러오지도 못한다.
"""
from __future__ import annotations

import asyncio
import logging

logger = logging.getLogger(__name__)


def _준비(product_id: str, category: str | None, feature_json: dict | None) -> None:
    from db.supabase_client import get_supabase

    sb = get_supabase()
    있는 = (
        sb.table("product_embeddings").select("product_id")
        .eq("product_id", product_id).limit(1).execute()
    ).data
    if 있는:
        return
    if not category or not feature_json:
        logger.warning("특징이 없어 특징 벡터를 만들지 못했다 %s", product_id)
        return

    from services.feature_text_builder import build_product_text

    문장 = build_product_text(category, feature_json)
    if not 문장:
        logger.warning("특징 문장이 비어 특징 벡터를 만들지 못했다 %s", product_id)
        return

    from services.embedding_service import EmbeddingService

    emb = EmbeddingService.get()
    # 그사이 인식 쪽이 먼저 저장했으면 그 값을 그대로 둔다
    sb.table("product_embeddings").upsert(
        {"product_id": product_id, "feature_vec": emb.embed(문장), "model_version": emb.model_version},
        on_conflict="product_id",
        ignore_duplicates=True,
    ).execute()


async def ensure(product_id: str, category: str | None, feature_json: dict | None) -> None:
    """특징 벡터가 없으면 만들어 저장한다. 실패해도 평가는 대체 상품 없이 이어 간다."""
    try:
        await asyncio.to_thread(_준비, product_id, category, feature_json)
    except Exception:
        logger.warning("특징 벡터를 준비하지 못했다 %s", product_id, exc_info=True)
