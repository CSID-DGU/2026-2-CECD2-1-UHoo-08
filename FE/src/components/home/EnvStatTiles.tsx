import { Droplets, Sun, Wind } from "lucide-react";
import type { EnvironmentSummary } from "../../api/homeApi";

/**
 * 최근 4주 환경 세 칸(자외선 높은 날, 미세먼지 나쁜 날, 평균 습도).
 * 홈 카드, 요즘 지내는 환경, 환경 기반 추천이 같이 쓴다. 값이 없으면 "—".
 *
 * tone: 칸 바탕. compact 면 홈 카드처럼 아이콘과 짧은 이름을 쓴다.
 */
export function EnvStatTiles({
  stats,
  tone = "tint",
  compact = false,
}: {
  stats: EnvironmentSummary["stats"];
  tone?: "tint" | "white" | "soft";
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
  const background = tone === "white" ? "bg-white" : tone === "soft" ? "bg-primary-50" : "bg-surface-tint";
  return (
    <div className="grid grid-cols-3 gap-2">
      {tiles.map(({ label, value, Icon }) => (
        <div key={label} className={`rounded-xl px-1 py-2.5 text-center ${background}`}>
          {compact && <Icon className="mx-auto mb-1 h-4 w-4 text-primary-400" aria-hidden="true" />}
          <p className="text-[11px] text-gray-400">{label}</p>
          <p className="mt-0.5 text-base font-bold tabular-nums text-gray-500">{value}</p>
        </div>
      ))}
    </div>
  );
}
