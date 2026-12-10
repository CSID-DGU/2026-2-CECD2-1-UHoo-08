"""
감성이 비어 있는 리뷰 조각을 의미 단위로 다시 나누고, 단위마다 감성을 채워 review_embeddings 에 다시 적재한다.

리뷰 조각의 감성은 이 스크립트가 채운다. 한 조각에 여러 얘기가 섞여 있으면 감성 하나로 정리할 수
없어서, 한 가지 측면에 대한 한 가지 평가마다 나눈다. 나누지 못해 통째로 남은 조각은
scripts.classify_review_sentiment 로 감성만 채운다.

상품 보강과 scripts/fill_product_types.py 가 새로 넣는 조각은 감성이 비어 있다. 이 스크립트를
다시 돌리면 그 조각만 의미 단위로 바뀐다.

기본은 계획만 보여 준다(모델은 부르고, 임베딩과 DB 쓰기는 하지 않는다). --apply 일 때만 쓴다.
--apply 전에 db/migrations/044_replace_review_chunks.sql 을 적용해야 한다.

사용법 (AI 디렉터리에서):
    python -m scripts.split_review_units --limit 20          # 상품 20개의 계획만
    python -m scripts.split_review_units --product <상품 id> # 한 상품의 계획만
    python -m scripts.split_review_units --apply             # 전체를 다시 적재
"""
import argparse
import asyncio
import json
import logging
import sys

from services.review_units_job import run

_표시 = {1: "긍정", 0: "중립", -1: "부정"}


def main() -> None:
    parser = argparse.ArgumentParser(description="리뷰 조각을 의미 단위로 다시 나누고 감성 채우기")
    parser.add_argument("--apply", action="store_true", help="임베딩하고 DB 에 쓴다. 없으면 계획만 보여 준다")
    parser.add_argument("--limit", type=int, default=None, help="처리할 상품 수 상한")
    parser.add_argument("--product", default=None, help="이 상품만 처리한다")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)

    나온 = asyncio.run(run(apply=args.apply, limit=args.limit, product_id=args.product))

    if not args.apply:
        for 원문, 단위들 in 나온.samples:
            print(f"\n[원문] {원문}")
            for 단위 in 단위들:
                print(f"  [{_표시[단위['sentiment']]}] {단위['text']}")
    stats = dict(나온.stats)
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    print(f"상품 {stats.get('products', 0)}개 (실패 {stats.get('products_failed', 0)}개), "
          f"옛 조각 {stats.get('chunks_split', 0)}개 → 새 단위 {stats.get('units', 0)}개, "
          f"나뉘지 않고 남은 조각 {stats.get('chunks_left', 0)}개")
    # 다른 상품은 끝까지 처리하되, 실패한 상품이 있으면 실패로 끝내 호출하는 쪽이 알게 한다
    if stats.get("products_failed", 0):
        print(f"실패한 상품 {stats['products_failed']}개. 처음 상태 그대로라 다시 실행하면 된다", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
