"""
마스터 상품명을 포장에 적히는 영문 제품명으로 바꿔 products.name_en 에 채운다(LLMRole.BATCH).

사진 인식은 포장에서 읽은 영문 이름을 이 값과 견준다. 영문 제품명이 비어 있는 상품은
한글 이름으로만 견준다. 새로 들어온 상품은 비어 있으므로, 다시 돌리면 그 상품만 채운다.
먼저 db/migrations/045_products_name_en.sql 을 적용해야 한다.

사용법 (AI 디렉터리에서):
    python -m scripts.translate_product_names --dry-run --limit 20   # 저장하지 않고 20개를 화면에
    python -m scripts.translate_product_names --brand LANEIGE       # 한 브랜드만
    python -m scripts.translate_product_names                       # 전체
"""
import argparse
import asyncio
import json
import logging
import sys
import time

from services.product_name_en_job import run, 보여줄_예시_수

# 미리 보기에서 --limit 을 주지 않았을 때 묻는 상품 수
미리보기_기본_수 = 보여줄_예시_수


def main() -> None:
    parser = argparse.ArgumentParser(description="마스터 상품명 영문 변환")
    parser.add_argument("--dry-run", action="store_true", help="DB 에 쓰지 않고 결과를 화면에 보여 준다")
    parser.add_argument("--limit", type=int, default=None, help="바꿀 상품 수 상한")
    parser.add_argument("--brand", default=None, help="이 브랜드(products.brand 그대로)의 상품만 바꾼다")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)

    limit = args.limit if args.limit is not None or not args.dry_run else 미리보기_기본_수
    시작 = time.perf_counter()
    나온 = asyncio.run(run(write=not args.dry_run, limit=limit, brand=args.brand))
    걸린_시간 = time.perf_counter() - 시작

    if args.dry_run:
        for 브랜드, 이름, 영문 in 나온.samples:
            print(f"[{브랜드}] {이름} → {영문}")
    stats = dict(나온.stats)
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    print(f"비어 있는 채로 남음 {stats.get('left_null', 0)}개, 걸린 시간 {걸린_시간:.0f}초")
    # 다른 묶음은 끝까지 처리하되, 저장에 실패한 상품이 있으면 실패로 끝내 호출하는 쪽이 알게 한다
    if stats.get("write_failed", 0):
        print(f"저장 실패 {stats['write_failed']}개. 다시 실행하면 그 상품만 다시 묻는다", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
