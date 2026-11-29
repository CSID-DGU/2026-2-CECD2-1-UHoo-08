import { Droplets, Sun, Wind } from "lucide-react";
import type { EnvironmentSummary } from "../../api/homeApi";

/**
 * 최근 4주 환경 세 칸(자외선 높은 날, 미세먼지 나쁜 날, 평균 습도).
 * 홈 카드, 요즘 지내는 환경, 환경 기반 추천이 같이 쓴다. 값이 없으면 "—".
 *
 * 카드 안에 놓일 때는 칸을 또 카드로 만들지 않고 세로 줄로만 나눈다(divided).
 * 단독으로 놓일 때만 칸마다 바탕을 깐다(tiles). compact 면 홈 카드처럼 아이콘과 짧은 이름을 쓴다.
 */
export function EnvStatTiles({
  stats,
  variant = "divided",
  compact = false,
}: {
  stats: EnvironmentSummary["stats"];
  variant?: "divided" | "tiles";
  compact?: boolean;
}) {
  const tiles = [
    {
      label: compact ? "자외선 6+" : "자외선 높은 날",
      value: stats ? `${stats.uvHighDays}일` : "—",
      Icon: Sun,
    },
    {
      label: compact ? "미세먼지 나쁨" : "미세먼지 나쁜 날",
      value: stats ? `${stats.dustBadDays}일` : "—",
      Icon: Wind,
    },
    {
      label: "평균 습도",
      value: stats?.avgHumidity != null ? `${stats.avgHumidity}%` : "—",
      Icon: Droplets,
    },
  ];
  const divided = variant === "divided";
  return (
    <div className={divided ? "grid grid-cols-3 divide-x divide-line-tint" : "grid grid-cols-3 gap-2"}>
      {tiles.map(({ label, value, Icon }) => (
        <div
          key={label}
          className={divided ? "px-1 py-2 text-center" : "rounded-xl bg-primary-50 px-1 py-2.5 text-center"}
        >
          {compact && <Icon className="mx-auto mb-1 h-4 w-4 text-primary-400" aria-hidden="true" />}
          <p className="text-[11px] text-gray-400">{label}</p>
          <p className="mt-0.5 text-base font-bold tabular-nums text-gray-500">{value}</p>
        </div>
      ))}
    </div>
  );
}
