import { ThumbsDown, ThumbsUp } from "lucide-react";

/**
 * 결과 카드의 "이 추천 어때요?"와 좋아요 · 별로예요 아이콘 버튼.
 * 누르면 onFeedback 으로 어느 쪽인지 알리고, 실제 의견은 피드백 시트에서 받는다.
 */
export function FeedbackButtons({
  name,
  sent = false,
  onFeedback,
  className = "",
}: {
  /** 버튼 읽기 이름에 붙일 제품 이름 */
  name: string;
  sent?: boolean;
  onFeedback: (liked: boolean) => void;
  className?: string;
}) {
  return (
    <div className={`flex min-h-8 items-center justify-between gap-1 text-[11px] text-slate-500 ${className}`}>
      <span>{sent ? "의견을 보냈어요" : "이 추천 어때요?"}</span>
      <span className="flex">
        <button
          type="button"
          onClick={() => onFeedback(true)}
          aria-label={`${name} 좋아요`}
          className="grid h-8 w-8 place-items-center rounded-lg hover:bg-slate-50"
        >
          <ThumbsUp aria-hidden="true" className="h-4 w-4" />
        </button>
        <button
          type="button"
          onClick={() => onFeedback(false)}
          aria-label={`${name} 별로예요`}
          className="grid h-8 w-8 place-items-center rounded-lg hover:bg-slate-50"
        >
          <ThumbsDown aria-hidden="true" className="h-4 w-4" />
        </button>
      </span>
    </div>
  );
}
