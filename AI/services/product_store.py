"""상품 마스터의 영문 제품명을 읽고 쓴다(db/migrations/045_products_name_en.sql).

동기 함수다. 일괄 스크립트가 asyncio.to_thread 로 감싸 부른다.
DB 모듈은 함수 안에서 가져온다.
"""
from __future__ import annotations

from typing import Any, Optional

_TABLE = "products"


def fetch_without_name_en(after_id: Optional[str], limit: int, brand: Optional[str] = None) -> list[dict[str, Any]]:
    """영문 제품명이 비어 있는 상품을 product_id 순으로 after_id 다음부터 limit 개 읽는다.

    바꾸지 못한 상품은 비어 있는 채로 남으므로, 쪽 번호가 아니라 마지막으로 읽은 id
    다음부터 읽는다. 그래야 그 상품을 다시 읽거나 건너뛰지 않는다.
    """
    from db.supabase_client import get_supabase

    조회 = get_supabase().table(_TABLE).select("product_id,brand,name").is_("name_en", "null")
    if brand:
        조회 = 조회.eq("brand", brand)
    if after_id:
        조회 = 조회.gt("product_id", after_id)
    return 조회.order("product_id").limit(limit).execute().data or []


def set_name_en(names: dict[str, str]) -> int:
    """상품 id 별 영문 제품명을 한 번에 저장하고, 바뀐 행 수를 돌려준다."""
    if not names:
        return 0
    from db.supabase_client import get_supabase

    아이디 = list(names)
    res = get_supabase().rpc(
        "set_product_names_en",
        {"ids": 아이디, "names": [names[i] for i in 아이디]},
    ).execute()
    return int(res.data or 0)
