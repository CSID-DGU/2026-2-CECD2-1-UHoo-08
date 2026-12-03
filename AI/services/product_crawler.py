"""
올리브영 카테고리별 제품 시딩.

Gemini (Google Search grounding)로 올리브영 실제 판매 제품을 조회하고,
feature_json 스키마에 맞게 추출한 뒤 Supabase에 저장한다.
제품 이미지는 services.product_image가 판매 페이지 og:image에서 확보해 Storage에 업로드한다.
"""
from __future__ import annotations

import json
import re
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from typing import Any, Dict, Iterable, List, Optional, Tuple

from google import genai

from config import settings
from db.supabase_client import get_supabase
from prompts.gemini_extraction import FEATURE_SCHEMAS, build_search_prompt
from prompts.product_types_text import PRODUCT_TYPE_RULE, category_label
from rules.product_candidate import check_candidate, clean_ingredients, find_duplicate
from rules.product_types import CATEGORY_NAMES, CATEGORY_TYPES, product_types
from services.gemini_search import organize, search_text
from services.product_image import ensure_product_image, fetch_image, store_image

# ── 카테고리 메타 ──────────────────────────────────────────────────────────

# 카테고리 이름과 종류, 특징 스키마는 상품 보강과 같은 것을 쓴다. 따로 적어 두면
# 크롤러로 넣은 상품만 다른 종류 이름으로 저장된다.
_CATEGORY_LABEL = {카테고리: category_label(카테고리) for 카테고리 in CATEGORY_TYPES}



# ── 프롬프트 (제품 정보만 — 이미지는 별도 호출) ──────────────────────────────

def _make_prompt(category: str, limit: int) -> str:
    label = _CATEGORY_LABEL[category]
    schema = FEATURE_SCHEMAS[category]
    return f"""올리브영에서 현재 실제 판매 중인 인기 {label} 제품을 {limit}개 검색하라.

각 제품의 실제 정보를 아래 JSON 형식으로 반환하라.
반드시 유효한 JSON만 출력하라. 설명 문장·마크다운·코드블록 출력 금지.

[출력 형식]
{{
  "products": [
    {{
      "name": "실제 제품명",
      "brand": "브랜드명 (영문 대문자, 예: LANEIGE)",
      "original_price": 정가(숫자, 원 단위),
      "average_score": 평점(소수점 1자리, 모르면 null),
      "review_count": 리뷰 수(숫자, 모르면 null),
      "review_summary": "한 줄 리뷰 요약 (없으면 null)",
      "skin_type_satisfaction": {{"skinType": "건성|지성|복합|민감 중 하나", "satisfactionPercent": 0~100 정수}},
      "price_options": [
        {{"platform": "올리브영", "price": 숫자, "shipping_fee": 0, "discount": 0, "coupon": 0, "final_price": 숫자}},
        {{"platform": "쿠팡", "price": 숫자, "shipping_fee": 0, "discount": 0, "coupon": 0, "final_price": 숫자}},
        {{"platform": "네이버쇼핑", "price": 숫자, "shipping_fee": 숫자, "discount": 0, "coupon": 0, "final_price": 숫자}}
      ],
      "image_url": "올리브영 CDN 이미지 직접 URL (예: https://image.oliveyoung.co.kr/...)",
      "oliveyoung_url": "https://www.oliveyoung.co.kr/store/goods/getGoodsDetail.do?goodsNo=...",
      "feature_json": {schema}
    }}
  ]
}}

[규칙]
- 올리브영에서 실제 판매 중인 제품만 포함
- image_url은 올리브영 상품 이미지 CDN 직접 URL (image.oliveyoung.co.kr 도메인, 조회 불가 시 null)
- oliveyoung_url은 해당 제품의 실제 올리브영 상품 상세 페이지 URL (조회 불가 시 null)
- price_options는 올리브영·쿠팡·네이버쇼핑 3개 플랫폼 기준, 모르면 해당 항목 제외
- skin_type_satisfaction: 리뷰에서 가장 많이 언급된 피부타입과 만족도 (모르면 null)
- feature_json의 해당 없는 필드는 반드시 null (생략 금지)
- 허용값 목록 외 값 사용 금지
{PRODUCT_TYPE_RULE}
- skin_concern, key_ingredient는 해당 항목만 배열로, 없으면 null
- brand는 영문 대문자 공식 브랜드명
- 모든 가격은 숫자만 (원 기호 제외)
"""


def _make_search_prompt(category: str, limit: int) -> str:
    """판매 상품을 글로 받는 프롬프트. JSON 을 요구하지 않아야 모델이 웹을 검색한다."""
    label = _CATEGORY_LABEL[category]
    return (
        f"올리브영에서 현재 판매 중인 인기 {label} 제품 {limit}개를 웹에서 검색해 정리하라. "
        "제품마다 정확한 제품명, 브랜드, 정가, 올리브영, 쿠팡, 네이버쇼핑 판매가, 평점, 리뷰 수, "
        "후기에서 반복되는 의견, 제품 특징을 적어라. 확인하지 못한 값은 확인 못 함이라고 적어라."
    )


_정리_규칙 = (
    "검색한 내용에 있는 제품만 넣는다. 개수가 모자라도 채우지 않는다. "
    "정가, 평점, 리뷰 수, 만족도, 주소는 검색한 내용에 있는 값만 쓰고 없으면 null 로 둔다. "
    "판매가를 확인하지 못한 매장은 price_options 에서 뺀다."
)


# ── 종류별로 찾기 (저장하지 않음) ───────────────────────────────────────────

def _feature_rules(category: str) -> Tuple[Dict[str, Tuple[str, ...]], List[str]]:
    """특징 스키마에서 키마다 쓸 수 있는 값과, 키 목록을 읽는다."""
    schema = FEATURE_SCHEMAS[category]
    keys = re.findall(r'"(\w+)":', schema)
    choices = {
        key: tuple(values.split(" | "))
        for key, values in re.findall(r'"(\w+)": "([^"]*)"', schema)
        if key != "product_type" and " | " in values
    }
    return choices, keys


def _make_type_search_prompt(
    category: str, product_type: str, limit: int, exclude: List[Dict[str, Any]]
) -> str:
    """한 종류의 판매 상품을 글로 받는 프롬프트."""
    prompt = (
        f"올리브영에서 현재 판매 중인 인기 {CATEGORY_NAMES[category]} 가운데 {product_type} 제품 {limit}개를 "
        f"웹에서 검색해 정리하라. {product_type}이 아닌 제품은 넣지 마라. 얼굴에 쓰는 제품만 넣고 바디, 헤어 제품은 빼라. 브랜드를 고르게 섞어라. "
        "같은 제품의 용량, 색상, 기획 세트는 하나로 보고, 제품명과 가격은 본품 하나를 기준으로 적어라. "
        "제품마다 정확한 제품명, 브랜드, 정가, 올리브영, 쿠팡, 네이버쇼핑 판매가, 평점, 리뷰 수, "
        "후기에서 반복되는 의견, 주요 성분, 제품 특징을 적어라. 확인하지 못한 값은 확인 못 함이라고 적어라."
    )
    if exclude:
        names = ", ".join(f"{p['brand']} {p['name']}" for p in exclude)
        prompt += f" 다음 제품은 이미 있으니 빼라: {names}"
    return prompt


def _make_type_rule(category: str, product_type: str, brands: Iterable[str]) -> str:
    return (
        f"{_정리_규칙} {product_type} 제품만 넣는다. "
        '제품마다 "key_ingredient" 를 주요 성분 이름 배열로 적고, 검색한 내용에 없으면 null 로 둔다. '
        "image_url 은 null 로 둔다. 특징도 검색한 내용에서 알 수 있는 값만 쓰고 모르면 null 로 둔다. "
        "brand 는 그 제품의 실제 브랜드다. 같은 브랜드가 아래에 있을 때만 그 표기를 쓰고, "
        f"없으면 다른 브랜드로 바꾸지 말고 실제 브랜드를 쓴다: {', '.join(sorted(set(brands)))}"
    )


_LOOK_UP_WORKERS = 4
_DETAIL_KEYS = ("original_price", "price_options", "average_score", "review_count",
                "skin_type_satisfaction", "key_ingredient")

_DETAIL_PROMPT = """아래 제품의 가격, 평점, 주요 성분을 JSON 으로 정리하라. 설명 없이 JSON 만 출력하라.
제품: {brand} {name}

{{"products": [{{
  "original_price": 본품 하나의 공식 정가(숫자),
  "price_options": [{{"platform": "올리브영 | 쿠팡 | 네이버쇼핑", "price": 숫자, "shipping_fee": 숫자, "final_price": 숫자}}],
  "average_score": 올리브영 평점(5점 만점, 소수점 1자리),
  "review_count": 올리브영 리뷰 수(숫자),
  "skin_type_satisfaction": {{"skinType": "건성 | 지성 | 복합 | 민감", "satisfactionPercent": 숫자}},
  "key_ingredient": ["주요 성분 이름"]
}}]}}"""

_DETAIL_RULE = (
    "검색한 내용에 있는 값만 쓰고 없으면 null 로 둔다. 판매가를 확인하지 못한 매장은 뺀다. "
    "1+1, 기획 세트, 다른 용량의 가격은 쓰지 않는다. final_price 는 할인이 적용된 실제 판매가다."
)


def _has_value(key: str, value: Any) -> bool:
    """자세히 찾은 값이 있는지. 리뷰 수만 0 이 있을 수 있고, 다른 값의 0 과 빈 목록은 모르는 값이다."""
    if key == "review_count" and value == 0:
        return not isinstance(value, bool)
    return bool(value)


def _look_up(client: Any, product: Dict[str, Any]) -> Dict[str, Any]:
    """상품 하나를 다시 찾아 확인한 가격, 평점, 성분. 여러 상품을 한 번에 찾으면 이 값들이 빠진다.

    찾지 못하면 빈 값이고, 앞에서 찾은 값을 그대로 쓴다.
    """
    try:
        found = search_text(client, build_search_prompt(product["name"], product["brand"], "", "", ""))
        rows = _parse_response(organize(client, _DETAIL_PROMPT.format(**product), found, _DETAIL_RULE))
        row = rows[0] if rows else {}
        return {key: row[key] for key in _DETAIL_KEYS if _has_value(key, row.get(key))}
    except Exception as e:
        print(f"[크롤러] 자세히 찾기 실패 {product['name']}: {type(e).__name__}")
        return {}


def find_by_type(
    category: str, product_type: str, limit: int, known: List[Dict[str, Any]]
) -> Dict[str, Any]:
    """한 종류의 상품을 찾아 검사한 결과. DB 에 저장하지 않는다.

    known 은 이미 있는 상품들(brand, name, feature_json)이다. 여러 종류를 이어서 찾을 때는
    앞에서 찾은 상품도 넣어 준다. 돌려주는 dropped 에는 버린 상품과 까닭이 있다.
    """
    if product_type not in CATEGORY_TYPES.get(category, ()):
        raise ValueError(f"{category} 에 없는 종류: {product_type}")

    client = genai.Client(api_key=settings.GEMINI_API_KEY)
    same_type = [p for p in known if product_type in product_types(p.get("feature_json"), category)]
    found = search_text(client, _make_type_search_prompt(category, product_type, limit, same_type))
    rule = _make_type_rule(category, product_type, (p["brand"] for p in known))
    raws = _parse_response(organize(client, _make_prompt(category, limit), found, rule))

    choices, keys = _feature_rules(category)
    passed: List[Tuple[Dict[str, Any], Dict[str, Any]]] = []
    dropped: List[Dict[str, Any]] = []

    def drop(raw: Dict[str, Any], reason: Optional[str]) -> None:
        dropped.append({"name": raw.get("name"), "brand": raw.get("brand"), "reason": reason})

    for raw in raws:
        # 가격은 뒤에서 하나씩 다시 찾으므로 아직 없어도 된다
        product, reason = check_candidate(raw, category, product_type, choices, keys, need_price=False)
        if product:
            duplicate = find_duplicate(product, [*known, *(p for _, p in passed)])
            if duplicate:
                product, reason = None, f"이미 있음 ({duplicate['name']})"
        if product:
            passed.append((raw, product))
        else:
            drop(raw, reason)

    products: List[Dict[str, Any]] = []
    passed = passed[:limit]
    with ThreadPoolExecutor(max_workers=_LOOK_UP_WORKERS) as executor:
        details = executor.map(lambda pair: _look_up(client, pair[1]), passed)
        for (raw, _), detail in zip(passed, details):
            # 자세히 찾은 값이 앞에서 찾은 값과 어긋나 검사에 걸리면 버린다
            product, reason = check_candidate({**raw, **detail}, category, product_type, choices, keys)
            if product:
                products.append(product)
            else:
                drop(raw, reason)
    return {"products": products, "dropped": dropped}


def find_ingredients(products: List[Dict[str, Any]]) -> List[List[str] | None]:
    """상품마다 다시 찾은 주요 성분. 찾지 못하면 None."""
    client = genai.Client(api_key=settings.GEMINI_API_KEY)
    with ThreadPoolExecutor(max_workers=_LOOK_UP_WORKERS) as executor:
        return [
            clean_ingredients(detail.get("key_ingredient"))
            for detail in executor.map(lambda p: _look_up(client, p), products)
        ]


# ── DB 저장 ────────────────────────────────────────────────────────────────

def _parse_response(text: str) -> List[Dict[str, Any]]:
    """답의 상품 목록. 모양이 어긋난 항목은 뺀다. JSON 이 아니면 예외다."""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```[a-z]*\n?", "", cleaned)
        cleaned = re.sub(r"\n?```$", "", cleaned)
    data = json.loads(cleaned)
    products = data.get("products") if isinstance(data, dict) else None
    if not isinstance(products, list):
        print("[크롤러] 답에 상품 목록이 없다")
        return []
    return [product for product in products if isinstance(product, dict)]


def _upsert_product(product: Dict[str, Any], category: str) -> Optional[str]:
    """products 테이블 upsert. 이미 존재하면 product_id 반환."""
    sb = get_supabase()
    name = product.get("name", "").strip()
    brand = product.get("brand", "").strip()
    if not name or not brand:
        return None

    cdn_image_url = product.get("image_url") or None
    print(f"[시딩] {name} / {brand} → image_url={cdn_image_url}")

    existing = (
        sb.table("products")
        .select("product_id, image_url")
        .eq("name", name)
        .eq("brand", brand)
        .limit(1)
        .execute()
    )
    if existing.data:
        product_id = existing.data[0]["product_id"]
        if not existing.data[0].get("image_url"):
            _set_product_image(product_id, brand, name, cdn_image_url)
        return product_id

    product_id = str(uuid.uuid4())
    image_url = _resolve_image(product_id, brand, name, cdn_image_url)

    res = sb.table("products").insert({
        "product_id": product_id,
        "name": name,
        "brand": brand,
        "category": category,
        "image_url": image_url,
        "original_price": product.get("original_price"),
    }).execute()
    return res.data[0]["product_id"] if res.data else None


def _resolve_image(product_id: str, brand: str, name: str, cdn_image_url: Optional[str]) -> Optional[str]:
    """Storage 사본의 public URL을 반환. 검증 못 한 외부 URL은 저장하지 않는다."""
    fetched = fetch_image(brand, name, hint_url=cdn_image_url)
    if not fetched:
        return None
    return store_image(product_id, *fetched)


def _set_product_image(product_id: str, brand: str, name: str, cdn_image_url: Optional[str]) -> None:
    ensure_product_image(product_id, brand, name, hint_url=cdn_image_url)


def _build_stores(price_options: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """price_options → stores 형식 변환 (product_repository.save_enriched 동일 패턴)."""
    # 가격을 모르는 매장은 뺀다. 0원으로 세면 최저가 표시가 틀린다
    price_options = [o for o in price_options if o.get("final_price") or o.get("price")]
    if not price_options:
        return []
    best_price = min((o.get("final_price") or o.get("price") or 0) for o in price_options)
    stores = []
    for opt in price_options:
        final_price = opt.get("final_price") or opt.get("price")
        shipping_fee = opt.get("shipping_fee") or 0
        stores.append({
            "storeName": opt.get("platform", ""),
            "price": final_price,
            "shippingInfo": "무료배송" if not shipping_fee else f"배송비 {shipping_fee}원",
            "isLowest": final_price == best_price,
        })
    return stores


def _upsert_product_data(product_id: str, product: Dict[str, Any], feature_json: Dict[str, Any]) -> None:
    """가격·리뷰·feature 데이터를 products 테이블에 단일 upsert."""
    sb = get_supabase()
    original_price = product.get("original_price")
    price_options = product.get("price_options") or []
    stores = _build_stores(price_options)
    lowest_price = min((s["price"] for s in stores if s["price"]), default=None)
    savings = (original_price - lowest_price) if (original_price and lowest_price) else None
    payload: Dict[str, Any] = {
        "product_id": product_id,
        "lowest_price": lowest_price,
        "savings": savings,
        "stores": stores,
        "review_summary": product.get("review_summary"),
        "average_score": product.get("average_score"),
        "review_count": product.get("review_count"),
        "skin_type_satisfaction": product.get("skin_type_satisfaction"),
        "feature_json": json.dumps(feature_json, ensure_ascii=False),
        "last_updated_at": datetime.utcnow().isoformat(),
    }
    if original_price:
        payload["original_price"] = original_price
    # save_enriched와 같은 이유로 update를 쓴다. upsert는 name 등 payload에
    # 없는 컬럼을 null로 만든 행을 삽입 시도해 NOT NULL 제약에 걸린다.
    payload.pop("product_id")
    sb.table("products").update(payload).eq("product_id", product_id).execute()


# ── 공개 함수 ──────────────────────────────────────────────────────────────

def crawl_and_seed(category: str, limit: int = 10) -> Dict[str, Any]:
    """
    Gemini로 올리브영 제품 조회 → 이미지 병렬 요청 → DB 저장.
    """
    if category not in _CATEGORY_LABEL:
        raise ValueError(f"지원하지 않는 카테고리: {category}. 허용: {list(_CATEGORY_LABEL)}")

    # TODO(llm): 웹 검색 그라운딩을 쓰는 호출이라 services.llm 의 채팅 래퍼에
    #            맞지 않는다. 이런 호출을 따로 묶을 때 같이 정리한다.
    client = genai.Client(api_key=settings.GEMINI_API_KEY)
    found = search_text(client, _make_search_prompt(category, limit))
    products = _parse_response(organize(client, _make_prompt(category, limit), found, _정리_규칙))

    def _process(p: Dict[str, Any]) -> Dict[str, Any]:
        feature_json = p.get("feature_json")
        if not feature_json:
            return {"status": "skipped", "name": p.get("name"), "brand": p.get("brand"), "reason": "feature_json 없음"}
        product_id = _upsert_product(p, category)
        if not product_id:
            return {"status": "skipped", "name": p.get("name"), "brand": p.get("brand"), "reason": "upsert 실패"}
        _upsert_product_data(product_id, p, feature_json)
        price_options = p.get("price_options") or []
        lowest = min((s["price"] for s in _build_stores(price_options)), default=None)
        return {
            "status": "saved",
            "name": p.get("name"),
            "brand": p.get("brand"),
            "original_price": p.get("original_price"),
            "lowest_price": lowest if lowest else None,
            "average_score": p.get("average_score"),
            "review_count": p.get("review_count"),
        }

    saved, skipped, errors = 0, 0, []
    product_results: List[Dict[str, Any]] = []

    with ThreadPoolExecutor(max_workers=5) as executor:
        futures = {executor.submit(_process, p): p for p in products}
        for future in as_completed(futures):
            p = futures[future]
            try:
                result = future.result()
                product_results.append(result)
                if result["status"] == "saved":
                    saved += 1
                else:
                    skipped += 1
            except Exception as e:
                errors.append({"name": p.get("name"), "error": str(e)})

    return {"saved": saved, "skipped": skipped, "errors": errors, "products": product_results}
