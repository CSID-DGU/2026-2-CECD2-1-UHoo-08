/**
 * 점수 내역 레이더 차트. 항목마다 만점 대비 비율(0~1)을 꼭짓점으로 그린다.
 * 항목이 셋보다 적으면 다각형이 안 되므로 그리지 않는다(부르는 쪽이 막대로 대신한다).
 */
export function ScoreRadar({
  rows,
  size = 260,
}: {
  rows: { key: string; label: string; ratio: number }[];
  size?: number;
}) {
  if (rows.length < 3) return null;
  const center = size / 2;
  // 좌우 글자("예산 적합" 등)가 잘리지 않게 바깥 여백을 넉넉히 둔다
  const radius = size / 2 - 62;
  const angle = (index: number) => -Math.PI / 2 + (index * 2 * Math.PI) / rows.length;
  const point = (index: number, ratio: number) => {
    const r = radius * Math.max(0, Math.min(1, ratio));
    return [center + r * Math.cos(angle(index)), center + r * Math.sin(angle(index))] as const;
  };
  const ring = (ratio: number) =>
    rows.map((_, index) => point(index, ratio).join(",")).join(" ");
  const shape = rows.map((row, index) => point(index, row.ratio).join(",")).join(" ");

  return (
    <svg
      viewBox={`0 0 ${size} ${size}`}
      className="mx-auto block w-full max-w-[300px]"
      role="img"
      aria-label={rows.map((row) => `${row.label} ${Math.round(row.ratio * 100)}%`).join(", ")}
    >
      {[0.25, 0.5, 0.75, 1].map((ratio) => (
        <polygon
          key={ratio}
          points={ring(ratio)}
          fill="none"
          stroke="var(--color-line-tint)"
          strokeWidth={1}
        />
      ))}
      {rows.map((row, index) => {
        const [x, y] = point(index, 1);
        return <line key={row.key} x1={center} y1={center} x2={x} y2={y} stroke="var(--color-line-tint)" strokeWidth={1} />;
      })}
      <polygon
        points={shape}
        fill="var(--color-primary-500)"
        fillOpacity={0.22}
        stroke="var(--color-primary-600)"
        strokeWidth={2}
        strokeLinejoin="round"
      />
      {rows.map((row, index) => {
        const [x, y] = point(index, row.ratio);
        return <circle key={row.key} cx={x} cy={y} r={3} fill="var(--color-primary-600)" />;
      })}
      {rows.map((row, index) => {
        const [x, y] = point(index, 1.2);
        const cos = Math.cos(angle(index));
        const anchor = Math.abs(cos) < 0.2 ? "middle" : cos > 0 ? "start" : "end";
        return (
          <text
            key={row.key}
            x={x}
            y={y}
            textAnchor={anchor}
            dominantBaseline="middle"
            fontSize={11}
            fill="var(--color-gray-400)"
          >
            {row.label}
          </text>
        );
      })}
    </svg>
  );
}
