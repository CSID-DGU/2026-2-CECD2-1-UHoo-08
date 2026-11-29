import { useRef, useState } from "react";
import { Heart, Star, ThumbsDown, ThumbsUp } from "lucide-react";
import { ResultBadges, type CardBadge } from "./ResultBadges";
import type { AiSearchProduct } from "../../api/productApi";
import { ProductThumbnail } from "../common/ProductThumbnail";
import { BoldText } from "../common/BoldText";

/** 보유 제품과 시간대를 나눠 쓰라는 배지. 카드 이미지 위에 "나눠 쓰기"로 따로 보여준다 */
function conflictBadge(badges?: CardBadge[] | null): CardBadge | null {
  return badges?.find((badge) => badge.type === "CONFLICT_SEPARATE" && badge.text) ?? null;
}

export function SearchProductCard({ product, rank, rankLabel, personalization, rating, reviewCount, showScore = true, reason, summary, feedbackSent, saved, onOpen, onToggleSaved, onFeedback, badges }: {
  product: AiSearchProduct;
  rank: number;
  rankLabel: string | null;
  personalization?: number | null;
  /** 인기 기준 결과의 평점과 리뷰 수. 점수 대신 보여준다 */
  rating?: number | null;
  reviewCount?: number | null;
  /** 점수 줄을 보여줄지. 제품명 검색 결과처럼 점수가 없는 목록은 숨긴다 */
  showScore?: boolean;
  /** 추천 이유 한 줄 */
  reason?: string | null;
  /** 점수 한 줄 요약. "**키워드**" 는 굵게. 있으면 추천 이유 대신 보여준다 */
  summary?: string | null;
  /** 이미 피드백을 보낸 제품 */
  feedbackSent?: boolean;
  saved?: boolean;
  onOpen: () => void;
  /** 없으면 관심 상품 버튼을 숨긴다 */
  onToggleSaved?: () => Promise<void>;
  /** 있으면 '이 추천 어땠나요' 버튼을 보여준다. liked 는 누른 쪽 */
  onFeedback?: (liked: boolean) => void;
  /** 결과 카드 배지(items[].badges) */
  badges?: CardBadge[] | null;
}) {
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const submitting = useRef(false);
  const score = Number.isFinite(personalization) ? personalization : Number.isFinite(product.matchScore) ? product.matchScore : null;
  const personal = Number.isFinite(personalization);
  const split = conflictBadge(badges);
  async function toggleSaved() {
    if (submitting.current || !onToggleSaved) return;
    submitting.current = true;
    setPending(true); setError("");
    try { await onToggleSaved(); }
    catch { setError("관심 상품을 변경하지 못했어요. 다시 눌러주세요."); }
    finally { submitting.current = false; setPending(false); }
  }
  return <article className="relative min-w-0 [container-type:inline-size]">
    <button type="button" onClick={onOpen} aria-label={`${product.name} 상세 보기`} className="block w-full rounded-xl text-left focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-primary-600">
      <div className="relative grid aspect-square w-full place-items-center overflow-hidden rounded-[14px] bg-surface-tint">
        {split ? <span className="absolute left-2 top-2 z-10 rounded-md border border-warn-400 bg-warn-50 px-2 py-0.5 text-[11px] font-semibold text-warn-700">나눠 쓰기</span> : <span className="absolute left-3 top-3 z-10 text-xs font-semibold text-slate-500">{rank}</span>}
        {rankLabel && <span className="absolute right-2 top-2 z-10 max-w-[calc(100%-40px)] rounded-md bg-white px-2 py-1 text-[11px] font-medium text-primary-700 shadow-sm">{rankLabel}</span>}
        {product.imageUrl ? <img src={product.imageUrl} alt="" loading={rank <= 2 ? "eager" : "lazy"} className="h-full w-full object-contain p-4" /> : <ProductThumbnail className="h-full w-full bg-surface-tint" shape={product.name.includes("쿠션") ? "cushion" : "bottle"} />}
      </div>
      <p className="mt-2.5 truncate text-[11px] tracking-wide text-slate-500">{product.brand}</p>
      <p className="mt-1 min-h-[39px] line-clamp-2 text-[13px] font-semibold leading-[1.5] text-slate-800">{product.name}</p>
      <p className="mt-1.5 min-h-5 text-sm font-semibold tabular-nums text-slate-800">{product.originalPrice != null ? `${product.originalPrice.toLocaleString("ko-KR")}원` : <span className="text-xs font-normal text-slate-500">가격 정보 없음</span>}</p>
      {showScore && <div className="mt-2.5 flex min-h-7 items-center justify-between gap-2 border-t border-slate-100 pt-2 text-[11px] text-slate-500">
        {score == null && rating != null ? <>
          <span className="flex gap-2"><span>평점</span>{reviewCount != null && <span>리뷰 {reviewCount.toLocaleString("ko-KR")}</span>}</span>
          <span className="text-xs font-semibold tabular-nums text-primary-600"><Star aria-hidden="true" className="mr-0.5 inline h-3 w-3 -translate-y-px fill-current" />{rating.toFixed(1)}</span>
        </> : <>
          <span>{score != null ? personal ? "피부 적합 점수" : "검색 점수" : "적합도 정보 없음"}</span>
          {score != null && <span className="text-xs font-semibold tabular-nums text-primary-600">{Math.round(score)}점</span>}
        </>}
      </div>}
      <ResultBadges badges={badges} className="mt-2" />
      {summary ? <p className="mt-1.5 line-clamp-2 text-[11px] leading-4 text-slate-600"><BoldText text={summary} boldClassName="font-semibold text-primary-700" /></p>
        : reason && <p className="mt-1.5 line-clamp-2 text-[11px] leading-4 text-slate-500">{reason}</p>}
    </button>
    {onFeedback && <div className="mt-1.5 flex min-h-8 items-center justify-between gap-1 text-[11px] text-slate-500">
      <span>{feedbackSent ? "의견을 보냈어요" : "이 추천 어때요?"}</span>
      <span className="flex">
        <button type="button" onClick={() => onFeedback(true)} aria-label={`${product.name} 좋아요`} className="grid h-8 w-8 place-items-center rounded-lg hover:bg-slate-50"><ThumbsUp aria-hidden="true" className="h-4 w-4" /></button>
        <button type="button" onClick={() => onFeedback(false)} aria-label={`${product.name} 별로예요`} className="grid h-8 w-8 place-items-center rounded-lg hover:bg-slate-50"><ThumbsDown aria-hidden="true" className="h-4 w-4" /></button>
      </span>
    </div>}
    {onToggleSaved && <button type="button" onClick={() => void toggleSaved()} disabled={pending} aria-label={`${product.name} 관심 상품`} aria-pressed={saved} className={`absolute right-2 top-[calc(100cqw-48px)] grid h-10 w-10 place-items-center rounded-full bg-white shadow-sm disabled:opacity-50 ${saved ? "text-primary-600" : "text-slate-500"}`}>
      <Heart aria-hidden="true" className="h-[18px] w-[18px]" fill={saved ? "currentColor" : "none"} strokeWidth={1.7} />
    </button>}
    {error && <p role="alert" className="mt-2 text-[11px] leading-4 text-red-700">{error}</p>}
  </article>;
}
