/** 결과 카드 배지(AI contracts BadgeType). text 는 화면에 그대로 쓰는 한 줄이다 */
export interface CardBadge {
  type: string;
  text: string;
}

const STYLE: Record<string, string> = {
  VALUE: "bg-ok-50 text-ok-700",
  ENV: "bg-primary-50 text-primary-700",
  TREND: "bg-primary-50 text-primary-700",
};

/**
 * 가성비·환경·요즘 언급 배지. 값이 아직 안 오면(AI 머지 전) 아무것도 그리지 않는다.
 * "나눠 쓰기"는 conflictBadge 로 따로 그리므로 여기서 뺀다.
 */
export function ResultBadges({
  badges,
  className = "",
}: {
  badges?: CardBadge[] | null;
  className?: string;
}) {
  const shown = (badges ?? []).filter(
    (badge) => badge.text && badge.type !== "CONFLICT_SEPARATE",
  );
  if (!shown.length) return null;
  return (
    <ul className={`flex flex-wrap gap-1 ${className}`}>
      {shown.map((badge) => (
        <li
          key={`${badge.type}-${badge.text}`}
          className={`max-w-full truncate rounded-md px-1.5 py-0.5 text-[10px] font-semibold ${STYLE[badge.type] ?? "bg-slate-100 text-slate-600"}`}
        >
          {badge.text}
        </li>
      ))}
    </ul>
  );
}
