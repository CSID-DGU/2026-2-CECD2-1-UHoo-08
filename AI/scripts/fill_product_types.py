"""상품이 없는 제품 종류에 상품을 채운다.

찾기와 저장을 나눈다. 찾은 상품은 .product_preview/ 에 종류마다 파일로 남으므로,
내용을 보고 잘못된 상품을 지운 뒤 저장한다.

    find   웹에서 종류별로 찾아 미리보기에 남긴다. DB 는 읽기만 한다.
           다시 실행하면 목표보다 모자란 만큼만 더 찾는다
    ingredients  미리보기의 상품 중 성분이 빈 상품의 성분을 다시 찾는다
    show   미리보기의 상품을 보여 준다
    save   미리보기의 상품을 이미지, 임베딩과 함께 저장한다. 이미 있는 상품은 건너뛴다

사용:
    cd AI
    python -m scripts.fill_product_types find --type 마스카라 --limit 5
    python -m scripts.fill_product_types find
    python -m scripts.fill_product_types show --category eye
    python -m scripts.fill_product_types save
"""
from __future__ import annotations

import argparse
import json
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from db.supabase_client import get_supabase
from rules.product_candidate import find_duplicate
from services.embedding_service import EmbeddingService
from services.feature_text_builder import build_product_text
from services.product_crawler import _build_stores, find_by_type, find_ingredients
from services.product_image import fetch_image, remove_image, store_image
from services.review_chunker import chunk_review

PREVIEW_DIR = Path(__file__).resolve().parent.parent / ".product_preview"

# 종류마다 채울 상품 수
TARGETS: dict[str, dict[str, int]] = {
    "eye": {"아이섀도": 20, "마스카라": 15, "아이브로우": 15, "아이프라이머": 5},
    "cheek": {"하이라이터": 12, "쉐딩": 12},
    "skincare": {
        "클렌징폼": 12, "클렌징오일": 12, "시트마스크": 12, "클렌징워터": 10, "젤크림": 10,
        "클렌징젤": 8, "클렌징밤": 8, "슬리핑팩": 8, "워시오프팩": 8, "스팟패치": 8, "아이크림": 8,
        "필링": 8, "립앤아이리무버": 6, "톤업크림": 6, "스크럽": 6, "클렌징밀크": 4,
    },
    "base": {"메이크업베이스": 10, "스킨틴트": 8, "메이크업픽서": 8, "컬러코렉터": 6, "씨씨크림": 5},
    "lip": {"립오일": 8, "립펜슬": 8, "립마스크": 6, "립스크럽": 4},
    "sun": {"선젤": 8, "선로션": 6, "선밀크": 6, "선파우더": 4},
}

# 한 번에 많이 물으면 검색한 값이 부실해진다. 나눠서 묻는다
_ROUNDS, _PER_ROUND = 4, 8
_PAGE = 1000
_IMAGE_WORKERS = 4
_SAVE_CHUNK = 20


def _known_products() -> list[dict[str, Any]]:
    """상품 전체. 응답 한도가 있어 나눠 읽는다."""
    rows: list[dict[str, Any]] = []
    while True:
        part = (
            get_supabase().table("products")
            .select("product_id, brand, name, feature_json")
            .order("product_id").range(len(rows), len(rows) + _PAGE - 1)
            .execute()
        ).data or []
        rows.extend(part)
        if len(part) < _PAGE:
            break
    for row in rows:
        if isinstance(row["feature_json"], str):
            try:
                row["feature_json"] = json.loads(row["feature_json"])
            except ValueError:
                row["feature_json"] = {}
    return rows


def _selected(category: str | None = None, product_type: str | None = None) -> list[tuple[str, str]]:
    return [
        (c, t) for c, types in TARGETS.items() for t in types
        if category in (None, c) and product_type in (None, t)
    ]


def _path(category: str, product_type: str) -> Path:
    return PREVIEW_DIR / f"{category}_{product_type}.json"


def _read(category: str, product_type: str) -> dict[str, Any]:
    path = _path(category, product_type)
    return json.loads(path.read_text("utf-8")) if path.exists() else {"products": [], "dropped": []}


def _write(category: str, product_type: str, data: dict[str, Any]) -> None:
    PREVIEW_DIR.mkdir(exist_ok=True)
    _path(category, product_type).write_text(json.dumps(data, ensure_ascii=False, indent=2), "utf-8")


def find(targets: list[tuple[str, str]], limit: int | None = None) -> None:
    known = _known_products()
    # 다른 종류의 미리보기에 있는 상품과도 겹치지 않게 한다
    for target in _selected():
        known += _read(*target)["products"]

    for category, product_type in targets:
        goal = limit or TARGETS[category][product_type]
        data = _read(category, product_type)
        for _ in range(_ROUNDS):
            need = goal - len(data["products"])
            if need <= 0:
                break
            try:
                # 검사에서 버리는 상품이 있어 조금 더 찾는다
                result = find_by_type(category, product_type, min(need + 2, _PER_ROUND), known)
            except Exception as e:
                print(f"  {product_type} 검색 실패: {type(e).__name__}: {str(e)[:120]}")
                continue
            new = result["products"][:need]
            data["products"] += new
            data["dropped"] += result["dropped"]
            known += new
            _write(category, product_type, data)
        print(f"{category} {product_type}: {len(data['products'])}/{goal}")


def ingredients(targets: list[tuple[str, str]]) -> None:
    for category, product_type in targets:
        data = _read(category, product_type)
        empty = [p for p in data["products"] if not p["feature_json"].get("key_ingredient")]
        if not empty:
            continue
        filled = 0
        for product, found in zip(empty, find_ingredients(empty)):
            if found:
                product["feature_json"]["key_ingredient"] = found
                filled += 1
        _write(category, product_type, data)
        print(f"{category} {product_type}: 성분 {filled}/{len(empty)}")


def show(targets: list[tuple[str, str]]) -> None:
    total = 0
    for category, product_type in targets:
        data = _read(category, product_type)
        total += len(data["products"])
        print(f"\n[{category} {product_type}] {len(data['products'])}/{TARGETS[category][product_type]}"
              f" (버림 {len(data['dropped'])})")
        for p in data["products"]:
            print(f"  {p['brand']} | {p['name']} | 정가 {p['original_price']:,}"
                  f" | 평점 {p['average_score']} | 리뷰 {p['review_count']}")
    print(f"\n합계 {total}")


def _image(product: dict[str, Any]) -> tuple[bytes, str] | None:
    try:
        return fetch_image(product["brand"], product["name"])
    except Exception as e:
        print(f"  이미지 실패 {product['name']}: {type(e).__name__}")
        return None


def _save_one(product: dict[str, Any], image: tuple[bytes, str] | None) -> bool:
    """상품 하나를 저장하고, 이미지까지 저장했는지 돌려준다.

    임베딩을 먼저 만들어, 만들지 못하면 상품도 넣지 않는다.
    """
    sb, emb = get_supabase(), EmbeddingService.get()
    vec = emb.embed(build_product_text(product["category"], product["feature_json"]))
    chunks = chunk_review(product["review_summary"]) if product["review_summary"] else []
    chunk_vecs = emb.embed_batch(chunks)

    product_id = str(uuid.uuid4())
    stores = _build_stores(product["price_options"])
    lowest = min(s["price"] for s in stores)
    image_url = store_image(product_id, *image) if image else None
    try:
        sb.table("products").insert({
            "product_id": product_id,
            "name": product["name"],
            "brand": product["brand"],
            "category": product["category"],
            "image_url": image_url,
            "original_price": product["original_price"],
            "lowest_price": lowest,
            "savings": max(product["original_price"] - lowest, 0),
            "stores": stores,
            "review_summary": product["review_summary"],
            "average_score": product["average_score"],
            "review_count": product["review_count"],
            "skin_type_satisfaction": product["skin_type_satisfaction"],
            "feature_json": json.dumps(product["feature_json"], ensure_ascii=False),
            "last_updated_at": datetime.now(timezone.utc).isoformat(),
        }).execute()
        sb.table("product_embeddings").insert(
            {"product_id": product_id, "feature_vec": vec, "model_version": emb.model_version}
        ).execute()
        if chunks:
            sb.table("review_embeddings").insert([
                {"product_id": product_id, "review_text": text, "embedding": v, "source": "GEMINI_EXTRACTED"}
                for text, v in zip(chunks, chunk_vecs)
            ]).execute()
    except Exception:
        # 임베딩 없이 남으면 다시 실행해도 있는 상품으로 보고 건너뛴다. 방금 넣은 상품만 지운다
        sb.table("products").delete().eq("product_id", product_id).execute()
        # 상품을 지우지 못하면 여기까지 오지 않는다. 남은 상품이 이미지를 쓰므로 이미지도 둔다
        if image_url:
            remove_image(product_id, image[1])
        raise
    return image_url is not None


def save(targets: list[tuple[str, str]], confirm=input) -> None:
    known, todo = _known_products(), []
    for target in targets:
        for product in _read(*target)["products"]:
            if not find_duplicate(product, known):
                todo.append(product)
                known.append(product)
    print(f"저장할 상품 {len(todo)}개 (이미 있는 상품은 뺐다)")
    if not todo or confirm("공유 DB 에 저장할까요? (yes): ").strip() != "yes":
        print("저장하지 않았다")
        return

    saved, no_image, failed = 0, [], []
    with ThreadPoolExecutor(_IMAGE_WORKERS) as pool:
        for start in range(0, len(todo), _SAVE_CHUNK):
            part = todo[start:start + _SAVE_CHUNK]
            for product, image in zip(part, pool.map(_image, part)):
                try:
                    has_image = _save_one(product, image)
                except Exception as e:
                    failed.append(product["name"])
                    print(f"  저장 실패 {product['name']}: {type(e).__name__}: {str(e)[:150]}")
                    continue
                saved += 1
                if not has_image:
                    no_image.append(product["name"])
            print(f"진행 {start + len(part)}/{len(todo)}")
    print(f"저장 {saved}, 실패 {len(failed)} {failed}, 이미지 없음 {len(no_image)} {no_image}")


def main() -> None:
    parser = argparse.ArgumentParser(description="상품이 없는 제품 종류에 상품을 채운다")
    parser.add_argument("command", choices=["find", "ingredients", "show", "save"])
    parser.add_argument("--category", choices=list(TARGETS))
    parser.add_argument("--type", help="제품 종류 하나")
    parser.add_argument("--limit", type=int, help="find 에서 종류마다 채울 수. 없으면 정해 둔 수")
    args = parser.parse_args()

    targets = _selected(args.category, args.type)
    if not targets:
        parser.error("채울 목록에 없는 종류입니다")
    if args.command == "find":
        find(targets, args.limit)
    elif args.command == "ingredients":
        ingredients(targets)
    elif args.command == "show":
        show(targets)
    else:
        save(targets)


if __name__ == "__main__":
    main()
