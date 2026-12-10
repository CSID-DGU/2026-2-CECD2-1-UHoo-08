"""리뷰 조각의 감성을 읽고 쓴다(db/migrations/043_review_sentiment.sql).

동기 함수다. 일괄 스크립트가 asyncio.to_thread 로 감싸 부른다.
DB 모듈은 함수 안에서 가져온다.
"""
from __future__ import annotations

from typing import Any, Optional

_TABLE = "review_embeddings"
# 한 번에 읽는 행 수. DB 응답 상한(supabase/config.toml 의 max_rows)과 같다
_한_쪽 = 1000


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


def products_with_unclassified() -> list[str]:
    """감성이 비어 있는 조각이 있는 상품 id 를 순서대로 중복 없이 모은다."""
    from db.supabase_client import get_supabase

    상품: dict[str, None] = {}
    시작 = 0
    while True:
        행들 = (
            get_supabase().table(_TABLE).select("product_id").is_("sentiment", "null")
            .order("product_id").range(시작, 시작 + _한_쪽 - 1).execute().data or []
        )
        for 행 in 행들:
            상품.setdefault(행["product_id"])
        if len(행들) < _한_쪽:
            return list(상품)
        시작 += _한_쪽


def fetch_unclassified_of_product(product_id: str) -> list[dict[str, Any]]:
    """상품 하나의 감성이 비어 있는 조각을 모두 읽는다.

    DB 는 한 번에 최대 1000행만 돌려준다. 그보다 많은 상품도 끝까지 읽도록, 마지막으로 읽은
    id 다음부터 다시 읽는다.
    """
    from db.supabase_client import get_supabase

    조각들: list[dict[str, Any]] = []
    while True:
        조회 = (
            get_supabase().table(_TABLE).select("id,product_id,review_text,source")
            .eq("product_id", product_id).is_("sentiment", "null")
        )
        if 조각들:
            조회 = 조회.gt("id", 조각들[-1]["id"])
        행들 = 조회.order("id").limit(_한_쪽).execute().data or []
        조각들 += 행들
        if len(행들) < _한_쪽:
            return 조각들


def replace_chunks(old_ids: list[str], new_rows: list[dict[str, Any]]) -> int:
    """옛 조각을 새 행으로 바꾸고, 넣은 행 수를 돌려준다.

    supabase-py 로는 넣기와 지우기를 한 트랜잭션으로 묶을 수 없다. 그래서 새 행을 먼저
    넣고 옛 조각을 지운다. 넣기가 실패하면 아무것도 바뀌지 않는다. 지우기가 실패하면
    방금 넣은 행을 지워 처음 상태로 돌리고 오류를 다시 낸다. 옛 조각을 먼저 지우면
    넣기가 실패했을 때 그 상품의 후기가 사라진다.
    """
    if not old_ids or not new_rows:
        return 0
    from db.supabase_client import get_supabase

    sb = get_supabase()
    넣은 = sb.table(_TABLE).insert(new_rows).execute().data or []
    try:
        sb.table(_TABLE).delete().in_("id", old_ids).execute()
    except Exception:
        넣은_id = [행["id"] for 행 in 넣은 if 행.get("id")]
        if 넣은_id:
            sb.table(_TABLE).delete().in_("id", 넣은_id).execute()
        raise
    return len(넣은)
