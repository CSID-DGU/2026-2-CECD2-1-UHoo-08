import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Check, X } from "lucide-react";
import { getRoutineCheck, type RoutineCheck } from "../../api/homeApi";
import AppLayout from "../../layouts/AppLayout";
import { BottomNav } from "../../components/common/BottomNav";
import { PageHeader } from "../../components/common/PageHeader";
import { ProductThumbnail } from "../../components/common/ProductThumbnail";

type Pair = RoutineCheck["pairs"][number];

const LEVEL = {
  AVOID: { label: "같이 쓰지 마세요", tone: "bg-danger-50 text-danger-600", mark: "×" },
  SEPARATE: { label: "시간대를 나눠 쓰세요", tone: "bg-warn-50 text-warn-700", mark: "!" },
  OK: { label: "같이 써도 괜찮아요", tone: "bg-ok-50 text-ok-700", mark: "✓" },
} as const;

const ORDER = { AVOID: 0, SEPARATE: 1, OK: 2 } as const;

const won = (value: number | null) =>
  value == null ? null : `${value.toLocaleString("ko-KR")}원`;

/**
 * 내 루틴 점검 (시안 23). 홈의 루틴 점검 카드와 보유 화장품의 충돌 배너에서 온다.
 *
 * GET /home/routine-check 하나로 그린다. 쓰는 제품끼리 짝지은 판정(pairs), 문제 조합의 대신 쓸
 * 제품(replacement), 아침·저녁 나누기(schedule). 아직 점검 전이면(checked=false) 안내만 보여준다.
 */
export function RoutineCheckPage() {
  const navigate = useNavigate();
  const [routine, setRoutine] = useState<RoutineCheck | null>(null);
  const [state, setState] = useState<"loading" | "ready" | "error">("loading");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let active = true;
    getRoutineCheck()
      .then(({ data }) => {
        if (!active) return;
        setRoutine({ ...data, pairs: Array.isArray(data?.pairs) ? data.pairs : [] });
        setState("ready");
      })
      .catch(() => {
        if (active) setState("error");
      });
    return () => {
      active = false;
    };
  }, [attempt]);

  const pairs = [...(routine?.pairs ?? [])].sort((a, b) => ORDER[a.level] - ORDER[b.level]);
  const replacement = routine?.replacement;
  // 대신 쓸 제품은 바꿀 제품이 들어 있는 첫 문제 조합 아래에 붙인다.
  const replaceIndex = replacement
    ? pairs.findIndex(
        (pair) =>
          pair.level !== "OK" &&
          (pair.a.userProductId === replacement.replaceTarget.userProductId ||
            pair.b.userProductId === replacement.replaceTarget.userProductId),
      )
    : -1;
  const urgent = pairs.filter((pair) => pair.level !== "OK");
  const fine = pairs.filter((pair) => pair.level === "OK");

  return (
    <AppLayout>
      <section className="min-h-screen bg-white px-5 pb-36 pt-10 text-slate-800">
        <PageHeader title="내 루틴 점검" onBack={() => navigate(-1)} />

        {state === "loading" && (
          <p role="status" className="mt-16 text-center text-caption text-slate-500">
            루틴을 점검하고 있어요
          </p>
        )}
        {state === "error" && (
          <div role="alert" className="mt-16 text-center">
            <p className="text-body2 text-slate-500">점검 결과를 불러오지 못했어요.</p>
            <button
              type="button"
              onClick={() => {
                setState("loading");
                setAttempt((count) => count + 1);
              }}
              className="mt-3 min-h-10 text-caption font-semibold text-primary-600"
            >
              다시 불러오기
            </button>
          </div>
        )}

        {state === "ready" && routine && !routine.checked && (
          <div className="mt-10 rounded-2xl bg-slate-50 px-5 py-8 text-center">
            <p className="text-body2 font-semibold text-slate-700">아직 점검 전이에요</p>
            <p className="mt-1 text-[11px] leading-5 text-slate-500">
              {routine.productCount
                ? "쓰시는 제품끼리 같이 써도 되는지 하루 한 번 점검해요. 조금 뒤에 다시 봐주세요."
                : "쓰고 있는 제품을 등록하면 같이 써도 되는지 점검해 드려요."}
            </p>
            {!routine.productCount && (
              <button
                type="button"
                onClick={() => navigate("/my/products/new")}
                className="mt-4 min-h-10 rounded-lg bg-primary-600 px-4 text-xs font-semibold text-white"
              >
                화장품 등록하기
              </button>
            )}
          </div>
        )}

        {state === "ready" && routine?.checked && (
          <>
            <h2 className="mt-6 text-xl font-bold">
              쓰시는 제품 {routine.productCount}개를 짝지어 봤어요
            </h2>
            <p className="mt-1 text-caption text-slate-500">성분표가 있는 제품끼리만 비교해요</p>

            <div className="mt-4 grid grid-cols-3 gap-2">
              {[
                { label: "괜찮아요", value: routine.counts.ok, tone: "bg-ok-50 text-ok-700" },
                { label: "나눠 쓰기", value: routine.counts.separate, tone: "bg-warn-50 text-warn-700" },
                { label: "피하기", value: routine.counts.avoid, tone: "bg-danger-50 text-danger-600" },
              ].map((item) => (
                <div key={item.label} className={`rounded-xl py-3 text-center ${item.tone}`}>
                  <p className="text-xl font-bold tabular-nums">{item.value}쌍</p>
                  <p className="text-[11px]">{item.label}</p>
                </div>
              ))}
            </div>

            {urgent.length > 0 && (
              <>
                <h2 className="mt-6 text-body2 font-semibold">먼저 볼 것</h2>
                <ul className="mt-2 grid gap-2">
                  {urgent.map((pair) => (
                    <li key={`${pair.a.userProductId}-${pair.b.userProductId}`}>
                      <PairCard
                        pair={pair}
                        replacement={pairs.indexOf(pair) === replaceIndex ? replacement ?? null : null}
                        onOpenProduct={(id) => navigate(`/product/${id}`)}
                      />
                    </li>
                  ))}
                </ul>
              </>
            )}

            {fine.length > 0 && (
              <>
                <h2 className="mt-6 text-body2 font-semibold">같이 써도 괜찮은 조합</h2>
                <ul className="mt-2 grid gap-2">
                  {fine.map((pair) => (
                    <li key={`${pair.a.userProductId}-${pair.b.userProductId}`}>
                      <PairCard pair={pair} replacement={null} onOpenProduct={() => {}} />
                    </li>
                  ))}
                </ul>
              </>
            )}

            {routine.schedule && (routine.schedule.morning.length > 0 || routine.schedule.evening.length > 0) && (
              <>
                <h2 className="mt-6 text-body2 font-semibold">이렇게 나눠 보세요</h2>
                <div className="mt-2 rounded-xl border border-slate-200 p-3">
                  {[
                    { label: "아침", items: routine.schedule.morning, tone: "bg-primary-50 text-primary-700" },
                    { label: "저녁", items: routine.schedule.evening, tone: "bg-primary-600 text-white" },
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
                  {routine.schedule.tip && (
                    <p className="mt-1 text-[11px] leading-5 text-slate-500">{routine.schedule.tip}</p>
                  )}
                </div>
              </>
            )}

            {routine.uncomparedCount > 0 && (
              <p className="mt-4 text-[11px] text-slate-400">
                성분 정보가 없어 {routine.uncomparedCount}개는 비교하지 못했어요
              </p>
            )}
          </>
        )}
      </section>
      <BottomNav />
    </AppLayout>
  );
}

function PairCard({
  pair,
  replacement,
  onOpenProduct,
}: {
  pair: Pair;
  replacement: RoutineCheck["replacement"];
  onOpenProduct: (productId: string) => void;
}) {
  const level = LEVEL[pair.level];
  const avoid = pair.level === "AVOID";
  return (
    <div className={`rounded-xl border p-3.5 ${avoid ? "border-danger-200" : "border-slate-200"}`}>
      <div className="flex items-start justify-between gap-2">
        <p className="flex min-w-0 flex-wrap items-center gap-1.5 text-caption font-semibold">
          <span>{pair.a.name}</span>
          {pair.level === "OK" ? (
            <Check aria-hidden="true" className="h-3.5 w-3.5 text-ok-700" />
          ) : avoid ? (
            <X aria-hidden="true" className="h-3.5 w-3.5 text-danger-600" />
          ) : (
            <span aria-hidden="true" className="font-bold text-warn-600">!</span>
          )}
          <span>{pair.b.name}</span>
        </p>
        <span className={`shrink-0 rounded-md px-2 py-0.5 text-[11px] font-semibold ${level.tone}`}>
          {pair.title || level.label}
        </span>
      </div>
      {pair.reason && <p className="mt-1 text-[11px] leading-5 text-slate-500">{pair.reason}</p>}

      {replacement && replacement.items.length > 0 && (
        <div className="mt-3 border-t border-dashed border-danger-200 pt-3">
          <p className="text-caption font-semibold">
            {replacement.replaceTarget.name} 대신 이런 건 어때요?
          </p>
          {replacement.message && (
            <p className="mt-0.5 text-[11px] leading-5 text-slate-500">{replacement.message}</p>
          )}
          <ul className="mt-2 grid gap-2">
            {replacement.items.map((item) => (
              <li key={item.productId}>
                <button
                  type="button"
                  onClick={() => onOpenProduct(item.productId)}
                  className="flex w-full items-center gap-3 rounded-xl border border-slate-200 bg-white p-2.5 text-left"
                >
                  <ProductThumbnail className="h-12 w-12 shrink-0 rounded-lg bg-surface-tint" />
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-caption font-semibold">{item.name}</span>
                    <span className="block truncate text-[11px] text-slate-500">
                      {[item.brand, won(item.price)].filter(Boolean).join(" · ")}
                    </span>
                    {item.badge && (
                      <span className="mt-1 inline-block rounded-md bg-ok-50 px-1.5 py-0.5 text-[10px] font-semibold text-ok-700">
                        {item.badge}
                      </span>
                    )}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
