import { useEffect, useRef, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { X } from "lucide-react";
import { getProductCompatibility, type ProductCompatibility } from "../../api/homeApi";
import { getProductDetail } from "../../api/productApi";
import AppLayout from "../../layouts/AppLayout";
import { PageHeader } from "../../components/common/PageHeader";
import { COMPAT_LEVEL } from "../../components/product/compatibility";
import { ScheduleRows } from "../../components/product/ScheduleRows";
import { beginSearchAnalysis, withDeadline } from "../../lib/searchAnalysis";

/**
 * 함께 쓰기 주의 (시안 24). 상품 상세의 궁합 배너에서 [자세히]로 온다.
 *
 * 이 제품 성분(ingredientA)과 쓰시는 제품 성분(ingredientB)이 왜 부딪히는지, 시간대를 어떻게
 * 나누면 되는지, 판단 근거를 보여준다. 응답은 GET /products/{productId}/compatibility 하나다.
 */
export function CompatibilityPage() {
  const navigate = useNavigate();
  const { productId } = useParams<{ productId: string }>();
  const [value, setValue] = useState<ProductCompatibility | null>(null);
  const [productName, setProductName] = useState<string | null>(null);
  const [state, setState] = useState<"loading" | "ready" | "error">("loading");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (!productId) return;
    let active = true;
    getProductCompatibility(productId)
      .then(({ data }) => {
        if (!active) return;
        setValue({ ...data, pairs: Array.isArray(data?.pairs) ? data.pairs : [], basis: Array.isArray(data?.basis) ? data.basis : [] });
        setState("ready");
      })
      .catch(() => {
        if (active) setState("error");
      });
    getProductDetail(productId)
      .then(({ data }) => {
        if (active) setProductName(data?.name ?? null);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [productId, attempt]);

  const pairs = value?.pairs ?? [];

  // [대신 쓸 제품 보기]: 상품 상세의 "나와 맞는지 알아보기"와 같은 상품 평가를 시작한다.
  // 평가 결과에 이 제품과 비슷한 대체 제품이 함께 온다.
  const [starting, setStarting] = useState(false);
  const [startError, setStartError] = useState("");
  const startingRef = useRef(false);
  async function showAlternatives() {
    if (!productId || !productName || startingRef.current) return;
    startingRef.current = true;
    setStarting(true);
    setStartError("");
    try {
      const { data } = await withDeadline(beginSearchAnalysis(productName, productId), 30_000);
      navigate("/recommendation/loading", { state: { jobId: data.jobId, productName, productId } });
    } catch {
      setStartError("분석을 시작하지 못했어요. 잠시 후 다시 시도해주세요.");
    } finally {
      startingRef.current = false;
      setStarting(false);
    }
  }

  return (
    <AppLayout>
      <section className="min-h-screen bg-white px-5 pb-32 pt-10 text-slate-800">
        <PageHeader title="함께 쓰기 주의" onBack={() => navigate(-1)} />

        {state === "loading" && (
          <p role="status" className="mt-16 text-center text-caption text-slate-500">
            함께 써도 되는지 확인하고 있어요
          </p>
        )}
        {state === "error" && (
          <div role="alert" className="mt-16 text-center">
            <p className="text-body2 text-slate-500">결과를 불러오지 못했어요.</p>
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
        {state === "ready" && !pairs.length && (
          <p className="mt-16 text-center text-body2 text-slate-500">
            지금 쓰시는 제품과 겹치는 성분이 없어요.
          </p>
        )}

        {state === "ready" &&
          pairs.map((pair, index) => {
            const avoid = pair.level === "AVOID";
            const level = COMPAT_LEVEL[pair.level];
            return (
              <article
                key={`${pair.userProductId}-${pair.ingredientA}-${pair.ingredientB}`}
                className={index > 0 ? "mt-8 border-t border-slate-100 pt-8" : "mt-6"}
              >
                <span
                  className={`rounded-md px-2 py-1 text-[11px] font-semibold ${level.tone}`}
                >
                  {level.short}
                </span>
                <h2 className="mt-3 text-lg font-bold leading-7">{pair.title}</h2>

                <div className="mt-4 flex items-stretch gap-2">
                  <div className="flex-1 rounded-xl bg-surface-tint px-2 py-4 text-center">
                    <p className="truncate text-[11px] text-slate-500">{productName ?? "이 제품"}</p>
                    <p className="mt-1 text-body2 font-semibold">{pair.ingredientA}</p>
                  </div>
                  <span
                    aria-hidden="true"
                    className={`grid w-8 shrink-0 place-items-center rounded-lg ${avoid ? "bg-danger-50 text-danger-600" : "bg-warn-50 text-warn-600"}`}
                  >
                    <X className="h-4 w-4" />
                  </span>
                  <div className="flex-1 rounded-xl bg-surface-tint px-2 py-4 text-center">
                    <p className="truncate text-[11px] text-slate-500">{pair.userProductName}</p>
                    <p className="mt-1 text-body2 font-semibold">{pair.ingredientB}</p>
                  </div>
                </div>

                <p className="mt-4 text-caption leading-6 text-slate-600">{pair.reason}</p>

                {pair.schedule && (pair.schedule.morning || pair.schedule.evening) && (
                  <>
                    <h3 className="mt-6 text-body2 font-semibold">이렇게 쓰면 괜찮아요</h3>
                    <div className="mt-2">
                      <ScheduleRows
                        morning={pair.schedule.morning ? [pair.schedule.morning] : []}
                        evening={pair.schedule.evening ? [pair.schedule.evening] : []}
                        tip={pair.schedule.tip}
                      />
                    </div>
                  </>
                )}
                {pair.schedule?.tip && !pair.schedule.morning && !pair.schedule.evening && (
                  <p className="mt-3 text-[11px] leading-5 text-slate-500">{pair.schedule.tip}</p>
                )}
              </article>
            );
          })}

        {state === "ready" && pairs.length > 0 && (
          <>
            <h2 className="mt-8 border-t border-slate-100 pt-6 text-body2 font-semibold">판단 근거</h2>
            <div className="mt-2 rounded-xl bg-primary-50 p-4">
              {value?.basis.map((line) => (
                <p key={line} className="text-[11px] leading-5 text-slate-600">
                  {line}
                </p>
              ))}
              <p className="mt-1 text-[11px] leading-5 text-slate-500">
                피부 반응은 사람마다 달라요. 참고로만 봐주세요.
              </p>
            </div>
          </>
        )}
      </section>

      {state === "ready" && pairs.length > 0 && (
        <div
          className="fixed bottom-0 left-1/2 z-20 grid w-full max-w-[430px] -translate-x-1/2 grid-cols-2 gap-2 bg-white px-5 pb-6 pt-3"
          style={{ paddingBottom: "max(24px, env(safe-area-inset-bottom))" }}
        >
          <button
            type="button"
            onClick={() => navigate(-1)}
            className="h-14 rounded-xl border border-slate-200 text-body2 text-slate-700"
          >
            그래도 살게요
          </button>
          <button
            type="button"
            onClick={() => void showAlternatives()}
            disabled={starting || !productName}
            className="h-14 rounded-xl bg-primary-600 text-body2 font-semibold text-white disabled:opacity-60"
          >
            {starting ? "분석을 시작하는 중" : "대신 쓸 제품 보기"}
          </button>
          {startError && (
            <p role="alert" className="col-span-2 text-center text-[11px] text-danger-700">
              {startError}
            </p>
          )}
        </div>
      )}
    </AppLayout>
  );
}
