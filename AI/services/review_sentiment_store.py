"""리뷰 조각의 감성을 읽고 쓴다(db/migrations/043_review_sentiment.sql).

동기 함수다. 일괄 스크립트가 asyncio.to_thread 로 감싸 부른다.
DB 모듈은 함수 안에서 가져온다.
"""
from __future__ import annotations

from typing import Any, Optional

_TABLE = "review_embeddings"


def fetch_unclassified(after_id: Optional[str], limit: int, product_id: Optional[str] = None) -> list[dict[str, Any]]:
    """감성이 비어 있는 조각을 id 순으로 after_id 다음부터 limit 개 읽는다.

    비어 있는 조각만 고르면 저장한 조각은 다음 쪽에서 빠지지만, 분류에 실패한 조각은
    그대로 남는다. 쪽 번호로 넘기면 그 조각을 다시 읽거나 건너뛰게 되므로, 마지막으로
    읽은 id 다음부터 읽는다.
    """
    from db.supabase_client import get_supabase

    조회 = get_supabase().table(_TABLE).select("id,review_text").is_("sentiment", "null")
    if product_id:
        조회 = 조회.eq("product_id", product_id)
    if after_id:
        조회 = 조회.gt("id", after_id)
    return 조회.order("id").limit(limit).execute().data or []


def save(sentiments: dict[str, int]) -> int:
    """조각 id 별 감성을 한 번에 저장하고, 바뀐 행 수를 돌려준다."""
    if not sentiments:
        return 0
    from db.supabase_client import get_supabase

    아이디 = list(sentiments)
    res = get_supabase().rpc(
        "set_review_sentiments",
        {"ids": 아이디, "vals": [sentiments[i] for i in 아이디]},
    ).execute()
    return int(res.data or 0)
