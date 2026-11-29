/** 아침 · 저녁 나누기 줄. 내 루틴 점검과 함께 쓰기 주의가 같이 쓴다. */
/** 칸이 비면 그 줄은 "없음"으로 보여준다 */
export function ScheduleRows({
  morning,
  evening,
  tip,
}: {
  morning: string[];
  evening: string[];
  tip?: string | null;
}) {
  return (
    <div className="rounded-xl border border-slate-200 p-3">
      {[
        { label: "아침", items: morning, tone: "bg-primary-50 text-primary-700" },
        { label: "저녁", items: evening, tone: "bg-primary-600 text-white" },
      ].map((row) => (
        <div key={row.label} className="flex items-start gap-2 py-1.5">
          <span className={`shrink-0 rounded-lg px-2.5 py-1 text-[11px] font-semibold ${row.tone}`}>
            {row.label}
          </span>
          <div className="flex flex-wrap gap-1.5">
            {row.items.length ? (
              row.items.map((name) => (
                <span key={name} className="rounded-lg border border-slate-200 px-2 py-1 text-[11px]">
                  {name}
                </span>
              ))
            ) : (
              <span className="py-1 text-[11px] text-slate-400">없음</span>
            )}
          </div>
        </div>
      ))}
      {tip && <p className="mt-1 text-[11px] leading-5 text-slate-500">{tip}</p>}
    </div>
  );
}
