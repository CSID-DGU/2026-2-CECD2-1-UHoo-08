"""
의미 단위로 나뉘지 않고 통째로 남은 리뷰 조각의 감성을 모델(LLMRole.BATCH)로 채운다.

리뷰 조각의 감성은 scripts.split_review_units 가 조각을 의미 단위로 다시 나누면서 채운다.
한 조각에 여러 얘기가 섞여 있으면 감성 하나로 정리할 수 없기 때문이다. 이 스크립트는
그 뒤에도 감성이 비어 있는 조각(나누기에 계속 실패한 조각)을 통째로 분류해 채운다.
split_review_units 보다 먼저 돌리면 조각이 나뉘지 않은 채 감성이 채워져, 그 조각은 다시
나뉘지 않는다.

후기 점수는 이 값을 부호로 쓴다. 분류하지 않은 조각만 남은 상품은 예전 계산(유사도 평균)으로 돈다.
먼저 db/migrations/043_review_sentiment.sql 을 적용해야 한다.

사용법 (AI 디렉터리에서):
    python -m scripts.classify_review_sentiment --dry-run --limit 20   # 저장하지 않고 20개를 화면에
    python -m scripts.classify_review_sentiment --product <상품 id>    # 한 상품만
    python -m scripts.classify_review_sentiment                        # 전체
"""
import argparse
import asyncio
import json
import logging
import sys

from services.review_sentiment_job import run, 보여줄_예시_수

# 미리 보기에서 --limit 을 주지 않았을 때 묻는 조각 수
미리보기_기본_수 = 보여줄_예시_수
_표시 = {1: "긍정", 0: "중립", -1: "부정"}


def _비율(stats: dict, 키: str) -> str:
    전체 = stats.get("classified", 0)
    return f"{stats.get(키, 0) / 전체 * 100:.1f}%" if 전체 else "-"


def main() -> None:
    parser = argparse.ArgumentParser(description="리뷰 조각 감성 일괄 분류")
    parser.add_argument("--dry-run", action="store_true", help="DB 에 쓰지 않고 분류 결과를 화면에 보여 준다")
    parser.add_argument("--limit", type=int, default=None, help="분류할 조각 수 상한")
    parser.add_argument("--product", default=None, help="이 상품의 조각만 분류한다")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)

    limit = args.limit if args.limit is not None or not args.dry_run else 미리보기_기본_수
    나온 = asyncio.run(run(write=not args.dry_run, limit=limit, product_id=args.product))

    if args.dry_run:
        for 글, 값 in 나온.samples:
            print(f"[{_표시[값]}] {글[:120]}")
    stats = dict(나온.stats)
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    print(f"긍정 {_비율(stats, 'positive')}, 중립 {_비율(stats, 'neutral')}, 부정 {_비율(stats, 'negative')}, "
          f"비어 있는 채로 남음 {stats.get('left_null', 0)}개")
    # 다른 묶음은 끝까지 처리하되, 저장에 실패한 조각이 있으면 실패로 끝내 호출하는 쪽이 알게 한다
    if stats.get("write_failed", 0):
        print(f"저장 실패 {stats['write_failed']}개. 다시 실행하면 그 조각만 다시 묻는다", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
