import type { ResultItem } from "../../api/recommendationQueryApi";
import { ProductThumbnail } from "../common/ProductThumbnail";
import { ResultBadges } from "./ResultBadges";
import { FeedbackButtons } from "../recommendation/FeedbackButtons";
import { won } from "../../lib/format";

/**
 * 가성비 검색 결과(시안 07)의 한 줄 목록형 카드.
 *
 * summary.valueSeeking 이 true 인 결과에서 그리드 카드 대신 쓴다. 가격과 가성비 근거 배지
 * (예: "평소보다 50% 저렴", "후기 24% 가성비 언급")를 한눈에 비교하게 한 줄로 놓는다.
 */
export function ValueProductRow({
  item,
  feedbackSent = false,
  onOpen,
  onFeedback,
}: {
  item: ResultItem;
  feedbackSent?: boolean;
  onOpen: () => void;
  onFeedback?: (liked: boolean) => void;
}) {
  const score = item.totalScore;
  return (
    <article className="rounded-2xl border border-slate-100 bg-white p-3">
      <button
        type="button"
        onClick={onOpen}
        aria-label={`${item.name} 상세 보기`}
        className="flex w-full items-start gap-3 text-left"
      >
        <div className="grid h-16 w-16 shrink-0 place-items-center overflow-hidden rounded-xl bg-surface-tint">
          {item.imageUrl ? (
            <img src={item.imageUrl} alt="" loading="lazy" className="h-full w-full object-contain p-1.5" />
          ) : (
            <ProductThumbnail className="h-full w-full bg-surface-tint [&>div]:scale-[0.7]" />
          )}
        </div>
        <div className="min-w-0 flex-1">
          <div className="flex items-start justify-between gap-2">
            <p className="line-clamp-2 text-[13px] font-semibold leading-5 text-slate-800">{item.name}</p>
            {score != null && (
              <span className="shrink-0 rounded-md bg-primary-50 px-1.5 py-0.5 text-[11px] font-semibold tabular-nums text-primary-600">
                {Math.round(score)}%
              </span>
            )}
          </div>
          <p className="truncate text-[11px] text-slate-500">{item.brand}</p>
          <p className="mt-1 text-sm font-semibold tabular-nums text-slate-800">
            {won(item.price) ?? <span className="text-xs font-normal text-slate-500">가격 정보 없음</span>}
          </p>
          <ResultBadges badges={item.badges} className="mt-1.5" />
        </div>
      </button>
      {onFeedback && (
        <FeedbackButtons name={item.name} sent={feedbackSent} onFeedback={onFeedback} className="mt-1" />
      )}
    </article>
  );
}
