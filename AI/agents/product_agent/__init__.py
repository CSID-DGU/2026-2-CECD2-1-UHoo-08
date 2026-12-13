import unicodedata
from typing import Callable, Optional

from models.extracted_product import ExtractedProduct
from models.product_response import ProductResponse
from agents.product_agent.gemini_enricher import enrich_product
from rules.product_types import product_types
from services.oliveyoung_page import product_name


def _브랜드(글: Optional[str]) -> str:
    """악센트를 뗀 대문자. 같은 브랜드를 SCÈNE, SCENE 으로 나눠 저장하지 않는다."""
    풀린 = unicodedata.normalize("NFKD", (글 or "").strip())
    return unicodedata.normalize("NFC", "".join(자 for 자 in 풀린 if not unicodedata.combining(자))).upper()


def _바로(함수: Callable, *인자) -> None:
    함수(*인자)


def _fill_image(product_id: str, product: ExtractedProduct) -> None:
    """판매 페이지의 이미지를 찾아 저장한다. 실패해도 인식은 그대로 진행한다.

    NFC 로 읽은 판매 페이지의 이미지를 먼저 쓴다. 보강에서 받은 주소는 모델이 지어내기도 해 쓰지 않는다.
    """
    try:
        ensure_product_image(
            product_id,
            product.brand or "",
            product.product_name or "",
            hint_url=product.image_url,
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
        find_existing,
        is_stale,
        save_enriched,
        save_new_product,
        save_oliveyoung_url,
    )
    from services.product_image import ensure_product_image
    _REPO_AVAILABLE = True
except ImportError:
    _REPO_AVAILABLE = False


def _category_of(product: ExtractedProduct) -> Optional[str]:
    return product.category.get("main") if isinstance(product.category, dict) else product.category


def _known_as(product: ExtractedProduct, row: dict) -> ExtractedProduct:
    """저장된 이름으로 바꾼 상품. 포장의 글자 대신 이 이름으로 검색하고 응답한다."""
    return product.model_copy(update={
        "product_name": row["name"],
        "brand": row["brand"],
        "category": {**(product.category or {}), "main": row.get("category") or _category_of(product)},
    })


def _save_enrichment(product_id: str, product: ExtractedProduct, enriched: dict, later: Optional[Callable]) -> None:
    if product.official_url:
        enriched = {**enriched, "oliveyoung_url": product.official_url}
    save_enriched(product_id, enriched, later)
    category, feature_json = _category_of(product), enriched.get("product_features")
    if feature_json and category:
        (later or _바로)(_embed_and_save, product_id, category, feature_json)


def run(product: ExtractedProduct, later: Optional[Callable] = None) -> ProductResponse:
    """
    1. 이미 있는 상품인지 찾는다
    2. 없으면 올리브영의 정식 상품명을 확인하고, 그 이름으로 다시 찾는다
    3. 그래도 없으면 정식 상품명으로 저장한다. 이름을 확인하지 못했거나, 제품 종류를 정하지 못해
       화장품이 아닌 것으로 보이면 저장하지 않는다
    4. 있던 상품이 stale(6h 초과)이면 Gemini로 가격·리뷰 보강

    찾지 못했으면 productId 가 빈 ProductResponse 를 돌려준다.
    임베딩과 이미지는 응답에 쓰지 않는다. later 를 주면 later(함수, *인자) 로 넘겨 뒤로 미룬다.
    """
    if not _REPO_AVAILABLE or not (product.product_name or "").strip():
        return ProductResponse()

    product = product.model_copy(update={"brand": _브랜드(product.brand)})
    enriched = None
    db_product = find_existing(product)
    if db_product is None:
        if not product.brand:
            return ProductResponse()
        enriched = enrich_product(product, need_official_name=not product.official_name)
        name = product_name(enriched.get("official_name") or product.official_name or "")
        if not name:
            return ProductResponse()
        product = product.model_copy(update={"product_name": name, "official_name": name, "product_name_ko": None})
        db_product = find_existing(product)
        # 헤어 세럼 같은 상품은 맞는 종류가 없다. 저장하면 피부 정보가 빈 채로 스킨케어 추천에 섞인다
        if db_product is None and not product_types(enriched.get("product_features")):
            print(f"[product_agent] 제품 종류를 정하지 못해 저장하지 않는다: {name}")
            return ProductResponse()

    is_new = db_product is None
    needs_enrich = is_new
    needs_image = False
    if is_new:
        new_id = save_new_product({
            "name": product.product_name,
            "brand": product.brand,
            "category": _category_of(product),
            "original_price": (enriched.get("price_data") or {}).get("original_price"),
        })
        # 검증 안 된 외부 URL을 넣으면 대부분 403으로 깨진다.
        # 실제로 받아본 뒤 Storage 사본 URL만 image_url에 남긴다.
        (later or _바로)(_fill_image, new_id, product)
        db_product = {"product_id": new_id}
        _save_enrichment(new_id, product, enriched, later)
    else:
        product = _known_as(product, db_product)
        needs_enrich = is_stale(db_product["product_id"])
        needs_image = not db_product.get("image_url")
        if needs_enrich:
            # 정식 상품명을 찾으며 이미 보강했으면 그 값을 쓴다
            if enriched is None:
                enriched = enrich_product(product)
            _save_enrichment(db_product["product_id"], product, enriched, later)
        else:
            url = product.official_url or (enriched or {}).get("oliveyoung_url")
            if url:
                save_oliveyoung_url(db_product["product_id"], url)

    # 있던 상품의 이미지는 바꾸지 않고, 비어 있을 때만 채운다
    if needs_image:
        (later or _바로)(_fill_image, db_product["product_id"], product)

    # 가격·리뷰·성분 결정: DB 캐시 우선, 없으면 Gemini 결과
    if not needs_enrich:
        gemini_price   = db_product.get("price_data") or {}
        review_summary = db_product.get("review_summary") or {}
        ingredients    = db_product.get("ingredients") or []
    else:
        gemini_price = enriched.get("price_data") or {}
        review_data  = enriched.get("review_data") or {}
        review_summary = {
            "aiSummary": review_data.get("summary", ""),
            "positive":  review_data.get("positive", []),
            "negative":  review_data.get("negative", []),
        }
        ingredients = enriched.get("ingredients") or []

    return ProductResponse(
        productId=db_product["product_id"],
        name=product.product_name,
        brand=product.brand,
        category=_category_of(product),
        geminiPrice=gemini_price,
        reviewSummary=review_summary,
        ingredients=ingredients,
    )
