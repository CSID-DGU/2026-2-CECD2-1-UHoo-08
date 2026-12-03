from typing import Callable, Optional

from models.extracted_product import ExtractedProduct
from models.product_response import ProductResponse
from agents.product_agent.gemini_enricher import enrich_product


def _바로(함수: Callable, *인자) -> None:
    함수(*인자)


def _fill_image(product_id: str, product: ExtractedProduct, enriched: Optional[dict] = None) -> None:
    """판매 페이지의 이미지를 찾아 저장한다. 실패해도 인식은 그대로 진행한다.

    NFC 로 읽은 판매 페이지의 이미지를 먼저 쓰고, 없으면 보강에서 찾은 주소를 쓴다.
    """
    try:
        ensure_product_image(
            product_id,
            product.brand or "",
            product.product_name or "",
            hint_url=product.image_url or (enriched or {}).get("image_url"),
        )
    except Exception as e:
        print(f"[product_agent] 이미지 확보 실패 {product_id}: {e}")


def _embed_and_save(product_id: str, category: str, feature_json: dict) -> None:
    """feature_json → bge-m3 임베딩 → product_embeddings 저장. 실패해도 무시."""
    try:
        from services.feature_text_builder import build_product_text
        from services.embedding_service import EmbeddingService
        from db.supabase_client import get_supabase

        text = build_product_text(category, feature_json)
        if not text:
            return
        emb = EmbeddingService.get()
        vec = emb.embed(text)
        get_supabase().table("product_embeddings").upsert({
            "product_id": product_id,
            "feature_vec": vec,
            "model_version": emb.model_version,
        }).execute()
    except Exception:
        pass

try:
    from agents.product_agent.product_repository import (
        find_by_name_brand,
        is_stale,
        save_enriched,
        save_new_product,
    )
    from services.product_image import ensure_product_image
    _REPO_AVAILABLE = True
except ImportError:
    _REPO_AVAILABLE = False


def run(product: ExtractedProduct, later: Optional[Callable] = None) -> ProductResponse:
    """
    1. product_repository로 DB 조회 (name + brand)
    2. stale(6h 초과)이거나 신규이면 Gemini로 가격·리뷰 보강
    3. ProductResponse 반환

    임베딩과 있던 상품의 빈 이미지는 응답에 쓰지 않는다. later 를 주면 later(함수, *인자) 로 넘겨 뒤로 미룬다.
    """
    db_product = None
    needs_enrich = True
    needs_image = False

    if _REPO_AVAILABLE:
        db_product = find_by_name_brand(
            name=product.product_name or "",
            brand=product.brand or "",
        )
        if db_product:
            needs_enrich = is_stale(db_product["product_id"])
            needs_image = not db_product.get("image_url")

    enriched = None
    if needs_enrich:
        enriched = enrich_product(product)
        if _REPO_AVAILABLE:
            if db_product:
                save_enriched(db_product["product_id"], enriched, later)
                category_val = (product.category or {}).get("main") if isinstance(product.category, dict) else product.category
                feature_json = enriched.get("product_features")
                if feature_json and category_val:
                    (later or _바로)(_embed_and_save, db_product["product_id"], category_val, feature_json)
            else:
                category_val = (product.category or {}).get("main") if isinstance(product.category, dict) else product.category
                original_price = (enriched.get("price_data") or {}).get("original_price")
                new_id = save_new_product({
                    "name": product.product_name,
                    "brand": product.brand,
                    "category": category_val,
                    "original_price": original_price,
                })
                # 검증 안 된 외부 URL을 넣으면 대부분 403으로 깨진다.
                # 실제로 받아본 뒤 Storage 사본 URL만 image_url에 남긴다.
                _fill_image(new_id, product, enriched)
                db_product = {"product_id": new_id}
                save_enriched(new_id, enriched, later)
                feature_json = enriched.get("product_features")
                if feature_json and category_val:
                    (later or _바로)(_embed_and_save, new_id, category_val, feature_json)

    # 있던 상품의 이미지는 바꾸지 않고, 비어 있을 때만 채운다
    if needs_image:
        (later or _바로)(_fill_image, db_product["product_id"], product, enriched)

    # 가격·리뷰·성분 결정: DB 캐시 우선, 없으면 Gemini 결과
    if db_product and not needs_enrich:
        gemini_price   = db_product.get("price_data") or {}
        review_summary = db_product.get("review_summary") or {}
        ingredients    = db_product.get("ingredients") or []
    elif enriched:
        gemini_price = enriched.get("price_data") or {}
        review_data  = enriched.get("review_data") or {}
        review_summary = {
            "aiSummary": review_data.get("summary", ""),
            "positive":  review_data.get("positive", []),
            "negative":  review_data.get("negative", []),
        }
        ingredients = enriched.get("ingredients") or []
    else:
        gemini_price = review_summary = {}
        ingredients = []

    category_main = (product.category or {}).get("main") if isinstance(product.category, dict) else product.category

    return ProductResponse(
        productId=db_product["product_id"] if db_product else None,
        name=product.product_name,
        brand=product.brand,
        category=category_main,
        geminiPrice=gemini_price,
        reviewSummary=review_summary,
        ingredients=ingredients,
    )
