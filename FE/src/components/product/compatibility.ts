/**
 * 성분 궁합 판정(OK · SEPARATE · AVOID)의 이름과 색, 아침 · 저녁 나누기 줄.
 * 홈 루틴 카드, 내 루틴 점검, 함께 쓰기 주의가 같이 쓴다.
 */

export type CompatLevel = "OK" | "SEPARATE" | "AVOID";

export const COMPAT_LEVEL: Record<
  CompatLevel,
  { short: string; label: string; tone: string }
> = {
  OK: { short: "괜찮아요", label: "같이 써도 괜찮아요", tone: "bg-ok-50 text-ok-700" },
  SEPARATE: { short: "나눠 쓰기", label: "시간대를 나눠 쓰세요", tone: "bg-warn-50 text-warn-700" },
  AVOID: { short: "피하기", label: "같이 쓰지 마세요", tone: "bg-danger-50 text-danger-600" },
};
