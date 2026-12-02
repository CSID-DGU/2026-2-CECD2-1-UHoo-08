import { useState } from "react";
import { submitFeedback, type ResultItem } from "../../api/recommendationQueryApi";
import type { FeedbackValue } from "./RecommendationFeedbackSheet";

type FeedbackResponse = Awaited<ReturnType<typeof submitFeedback>>["data"];

/**
 * 추천 결과의 "이 추천, 어땠나요?" 흐름. 검색 결과와 상품 평가 보고서가 같이 쓴다.
 *
 * open 으로 피드백 시트를 열고, send 로 보낸다. 보낸 뒤 서버 응답(문구, 되돌릴 가중치 변경)은
 * onSent 로 넘겨 화면마다 알림을 다르게 띄울 수 있게 한다.
 */
export function useResultFeedback(
  jobId: string | null | undefined,
  onSent: (data: FeedbackResponse | undefined) => void,
) {
  const [target, setTarget] = useState<{ item: ResultItem; liked: boolean } | null>(null);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  const [sent, setSent] = useState<Record<string, true>>({});

  function open(item: ResultItem, liked: boolean) {
    setError("");
    setTarget({ item, liked });
  }

  async function send(value: FeedbackValue) {
    if (!jobId || !target) return;
    setSending(true);
    setError("");
    try {
      const { data } = await submitFeedback(jobId, {
        productId: target.item.productId,
        vote: value.liked ? "UP" : "DOWN",
        reasonTags: value.liked || !value.reasons.length ? undefined : value.reasons,
        comment: value.liked || !value.comment ? undefined : value.comment,
      });
      setSent((previous) => ({ ...previous, [target.item.productId]: true }));
      setTarget(null);
      onSent(data);
    } catch {
      setError("피드백을 보내지 못했어요. 다시 시도해주세요.");
    } finally {
      setSending(false);
    }
  }

  return {
    target,
    sending,
    error,
    /** 이 결과에서 의견을 보낸 제품 */
    sent,
    open,
    close: () => setTarget(null),
    send,
    /** 새 결과를 보여줄 때 보낸 표시를 지운다 */
    reset: () => setSent({}),
  };
}
