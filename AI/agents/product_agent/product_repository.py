from datetime import datetime, timezone, timedelta
from typing import Callable, Optional

from db.product_reader import list_products_meta
from db.supabase_client import get_supabase
from models.extracted_product import ExtractedProduct
from rules import name_matching
from rules.product_candidate import find_duplicate

_STALE_HOURS = 6
_OLIVE_YOUNG = "올리브영"

_COLUMNS = (
    "product_id, name, brand, category, image_url, original_price, "
    "lowest_price, savings, stores, review_summary, "
    "average_score, review_count, skin_type_satisfaction, "
    "feature_json, last_updated_at"
)

# 이름이 이만큼 겹쳐야 같은 상품으로 본다. 사용자가 고르는 후보가 아니라 바로 정하므로 높게 둔다
_SAME_NAME = 0.9


def find_by_name_brand(name: str, brand: str) -> Optional[dict]:
    """products 단일 조회 후 product_agent용 dict 반환."""
    sb = get_supabase()

    res = (
        sb.table("products")
        .select(_COLUMNS)
        .ilike("name", name)
        .ilike("brand", brand)
        .limit(1)
        .execute()
    )
    return _to_product(res.data[0]) if res.data else None


def find_by_id(product_id: str) -> Optional[dict]:
    res = (
        get_supabase().table("products").select(_COLUMNS)
        .eq("product_id", product_id).limit(1).execute()
    )
    return _to_product(res.data[0]) if res.data else None


def find_existing(product: ExtractedProduct) -> Optional[dict]:
    """읽은 이름, 브랜드와 같은 상품. 용량이나 한글 표기만 다른 상품도 찾는다."""
    name, brand = product.product_name or "", product.brand or ""
    if name and brand:
        found = find_by_name_brand(name, brand)
        if found:
            return found

    known = list_products_meta()
    for a_name in (product.official_name, name, product.product_name_ko):
        duplicate = find_duplicate({"name": a_name, "brand": brand}, known) if a_name else None
        if duplicate:
            return find_by_id(duplicate["id"])

    answer = {
        "brand": brand, "brand_ko": product.brand_ko,
        "product_name": name, "product_name_ko": product.product_name_ko,
    }
    same = [
        c for c in name_matching.match(answer, known)
        if c.brand_match == 1.0 and c.name_match >= _SAME_NAME
    ]
    # 비슷한 상품이 여럿이면 어느 것인지 알 수 없다
    return find_by_id(same[0].product["id"]) if len(same) == 1 else None


def _to_product(row: dict) -> dict:
    """products 행을 product_agent용 dict 로 바꾼다."""
    feature_json = row.get("feature_json") or {}
    if isinstance(feature_json, str):
        import json
        try:
            feature_json = json.loads(feature_json)
        except Exception:
            feature_json = {}

    price_data = {
        "lowestPrice": row.get("lowest_price"),
        "savings": row.get("savings"),
        "stores": row.get("stores") or [],
        "cachedAt": str(row.get("last_updated_at") or ""),
    }

    review_summary = {
        "aiSummary": row.get("review_summary") or "",
        "averageScore": row.get("average_score"),
        "totalCount": row.get("review_count"),
        "skinTypeSatisfaction": row.get("skin_type_satisfaction"),
    }

    ingredients = feature_json.get("key_ingredient") or []

    return {
        "product_id": row["product_id"],
        "name": row["name"],
        "brand": row["brand"],
        "category": row["category"],
        "image_url": row.get("image_url"),
        "original_price": row.get("original_price"),
        "price_data": price_data,
        "review_summary": review_summary,
        "ingredients": ingredients,
    }


def is_stale(product_id: str) -> bool:
    """products.last_updated_at 기준 6시간 초과면 True."""
    sb = get_supabase()
    res = (
        sb.table("products")
        .select("last_updated_at")
        .eq("product_id", product_id)
        .limit(1)
        .execute()
    )
    if not res.data or not res.data[0].get("last_updated_at"):
        return True

    last_updated = datetime.fromisoformat(res.data[0]["last_updated_at"])
    if last_updated.tzinfo is None:
        last_updated = last_updated.replace(tzinfo=timezone.utc)

    return datetime.now(timezone.utc) - last_updated > timedelta(hours=_STALE_HOURS)


def save_new_product(product: dict) -> str:
    """products 테이블에 신규 상품 INSERT. 생성된 product_id(UUID) 반환."""
    sb = get_supabase()
    res = (
        sb.table("products")
        .insert({
            "name": product.get("name") or "",
            "brand": product.get("brand") or "",
            "category": product.get("category") or "",
            "original_price": product.get("original_price"),
            "image_url": product.get("image_url"),
        })
        .execute()
    )
    return res.data[0]["product_id"]


def _saved_stores(product_id: str) -> list[dict]:
    res = get_supabase().table("products").select("stores").eq("product_id", product_id).limit(1).execute()
    stores = next((row.get("stores") for row in res.data or []), None)
    return stores if isinstance(stores, list) else []


def _saved_urls(product_id: str) -> dict[str, str]:
    """이미 저장한 판매처 이름 → 구매 주소. 가격을 새로 읽어도 주소는 지킨다."""
    return {
        store["storeName"]: store["purchaseUrl"]
        for store in _saved_stores(product_id)
        if store.get("storeName") and store.get("purchaseUrl")
    }


def save_oliveyoung_url(product_id: str, url: str) -> None:
    """저장된 올리브영 판매처에 구매 주소만 더한다. 가격과 갱신 시각은 그대로 둔다."""
    stores = _saved_stores(product_id)
    updated = [
        {**store, "purchaseUrl": url} if store.get("storeName") == _OLIVE_YOUNG else store
        for store in stores
    ]
    if updated != stores:
        get_supabase().table("products").update({"stores": updated}).eq("product_id", product_id).execute()


def save_enriched(product_id: str, enriched: dict, later: Optional[Callable] = None) -> None:
    """Gemini 보강 결과를 products 테이블에 upsert.

    later 를 주면 후기 임베딩을 later(함수, *인자) 로 넘긴다. 없으면 바로 저장한다.
    """
    import json as _json
    sb = get_supabase()

    price_data = enriched.get("price_data") or {}
    best = price_data.get("best_option") or {}
    options = price_data.get("options") or []
    lowest_price = best.get("final_price")
    original_price = price_data.get("original_price") or None
    savings = (original_price - lowest_price) if (original_price and lowest_price) else None

    urls = _saved_urls(product_id)
    if enriched.get("oliveyoung_url"):
        urls[_OLIVE_YOUNG] = enriched["oliveyoung_url"]

    best_platform = best.get("platform", "")
    stores = [
        {
            "storeName": opt.get("platform", ""),
            "price": opt.get("final_price"),
            "shippingInfo": "무료배송" if not opt.get("shipping_fee") else f"배송비 {opt['shipping_fee']}원",
            "isLowest": opt.get("platform") == best_platform,
            # 모르는 주소는 담지 않는다
            **({"purchaseUrl": urls[opt["platform"]]} if opt.get("platform") in urls else {}),
        }
        for opt in options
        # 가격을 모르는 매장은 빼야 한다. 화면이 가격을 숫자로 읽는다
        if opt.get("final_price")
    ]

    review_data = enriched.get("review_data") or {}
    feature_json = enriched.get("product_features") or {}

    payload: dict = {
        "product_id": product_id,
        "lowest_price": lowest_price,
        "savings": savings,
        "stores": stores,
        "review_summary": review_data.get("summary") or "",
        "average_score": review_data.get("average_score"),
        "review_count": review_data.get("review_count"),
        "skin_type_satisfaction": review_data.get("skin_type_satisfaction"),
        "last_updated_at": datetime.now(timezone.utc).isoformat(),
    }
    if original_price:
        payload["original_price"] = original_price
    if feature_json:
        payload["feature_json"] = _json.dumps(feature_json, ensure_ascii=False)

    # upsert가 아니라 update다. upsert는 payload에 없는 컬럼까지 포함한 행을
    # 새로 만들어 보므로 name NOT NULL에 걸려 통째로 실패하고, 통과하더라도
    # brand·category·image_url을 null로 덮어쓴다. 여기는 기존 행의 보강용이다.
    product_id_val = payload.pop("product_id")
    sb.table("products").update(payload).eq("product_id", product_id_val).execute()

    # review_embeddings 저장 (실패해도 무시)
    if review_data:
        if later is None:
            _save_review_embeddings(product_id, review_data)
        else:
            later(_save_review_embeddings, product_id, review_data)


def _save_review_embeddings(product_id: str, review_data: dict) -> None:
    """Gemini 리뷰 데이터 → 청킹 → bge-m3 임베딩 → review_embeddings 저장."""
    try:
        from services.review_chunker import chunk_review
        from services.embedding_service import EmbeddingService

        sb = get_supabase()
        sb.table("review_embeddings").delete().eq("product_id", product_id).execute()

        texts: list = []
        for item in (review_data.get("positive") or []):
            texts.extend(chunk_review(item))
        for item in (review_data.get("negative") or []):
            texts.extend(chunk_review(item))
        summary = review_data.get("summary") or ""
        if summary:
            texts.extend(chunk_review(summary))

        if not texts:
            return

        emb = EmbeddingService.get()
        vecs = emb.embed_batch(texts)
        rows = [
            {
                "product_id": product_id,
                "review_text": text,
                "embedding": vec,
                "source": "GEMINI_EXTRACTED",
            }
            for text, vec in zip(texts, vecs)
        ]
        sb.table("review_embeddings").insert(rows).execute()
    except Exception:
        pass
