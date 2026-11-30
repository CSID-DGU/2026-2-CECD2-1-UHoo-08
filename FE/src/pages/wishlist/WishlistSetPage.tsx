import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { apiErrorCode } from "../../api/recommendationQueryApi";
import { deleteWishlistSet, getWishlistSet, type WishlistSet } from "../../api/wishlistApi";
import { PageHeader } from "../../components/common/PageHeader";
import { ProductThumbnail } from "../../components/common/ProductThumbnail";
import AppLayout from "../../layouts/AppLayout";
import { won } from "../../lib/format";

/**
 * 찜한 세트 상세. 찜할 때의 이름 · 설명 · 합계 · 예산과 구성 제품을 보여주고, 찜을 해제할 수 있다.
 * 해제는 구성 제품까지 지우고 되돌릴 수 없어서 한 번 더 묻는다.
 */
export function WishlistSetPage() {
  const navigate = useNavigate();
  const { setId } = useParams<{ setId: string }>();
  const [set, setSet] = useState<WishlistSet | null>(null);
  const [state, setState] = useState<"loading" | "ready" | "missing" | "error">("loading");
  const [confirming, setConfirming] = useState(false);
  const [removing, setRemoving] = useState(false);
  const [removeError, setRemoveError] = useState("");

  useEffect(() => {
    if (!setId) return;
    let active = true;
    getWishlistSet(setId)
      .then(({ data }) => {
        if (!active) return;
        setSet({ ...data, items: Array.isArray(data?.items) ? data.items : [] });
        setState("ready");
      })
      .catch((error) => {
        if (active) setState(apiErrorCode(error) === "NOT_FOUND" ? "missing" : "error");
      });
    return () => {
      active = false;
    };
  }, [setId]);

  async function remove() {
    if (!setId || removing) return;
    setRemoving(true);
    setRemoveError("");
    try {
      await deleteWishlistSet(setId);
      navigate("/wishlist", { replace: true });
    } catch (error) {
      // 이미 지워진 세트면 지운 것으로 본다.
      if (apiErrorCode(error) === "NOT_FOUND") navigate("/wishlist", { replace: true });
      else setRemoveError("찜을 해제하지 못했어요. 다시 시도해주세요.");
    } finally {
      setRemoving(false);
    }
  }

  return (
    <AppLayout>
      <section className="min-h-screen bg-white px-5 pb-36 pt-10 text-gray-500">
        <PageHeader title="찜한 세트" onBack={() => navigate(-1)} />

        {state === "loading" && (
          <p role="status" className="mt-16 text-center text-caption text-gray-400">
            세트를 불러오고 있어요
          </p>
        )}
        {state === "missing" && (
          <p className="mt-16 text-center text-body2 text-gray-400">찜이 해제된 세트예요.</p>
        )}
        {state === "error" && (
          <p role="alert" className="mt-16 text-center text-body2 text-gray-400">
            세트를 불러오지 못했어요.
          </p>
        )}

        {state === "ready" && set && (
          <>
            <h2 className="mt-6 text-xl font-bold">{set.label}</h2>
            {set.description && <p className="mt-1 text-caption text-gray-400">{set.description}</p>}
            {set.rawQuery && <p className="mt-2 text-[11px] text-gray-300">‘{set.rawQuery}’로 찾은 조합</p>}

            <dl className="mt-5 grid grid-cols-3 divide-x divide-line-tint rounded-2xl bg-surface-tint py-3 text-center">
              <div>
                <dt className="text-[11px] text-gray-400">합계</dt>
                <dd className="mt-0.5 text-base font-bold tabular-nums">{won(set.totalPrice)}</dd>
              </div>
              <div>
                <dt className="text-[11px] text-gray-400">예산</dt>
                <dd className="mt-0.5 text-base font-bold tabular-nums">{won(set.budget, "—")}</dd>
              </div>
              <div>
                <dt className="text-[11px] text-gray-400">총점</dt>
                <dd className="mt-0.5 text-base font-bold tabular-nums">{set.totalScore}점</dd>
              </div>
            </dl>
            {set.remaining != null && (
              <p className={`mt-2 text-[11px] ${set.remaining < 0 ? "text-danger-700" : "text-primary-700"}`}>
                {set.remaining < 0
                  ? `예산을 ${won(-set.remaining)} 넘었어요`
                  : `예산까지 ${won(set.remaining)} 남았어요`}
              </p>
            )}

            <h3 className="mt-6 text-body2 font-semibold">구성 제품 {set.itemCount}개</h3>
            <ul className="mt-2 divide-y divide-gray-100">
              {set.items.map((item) => (
                <li key={`${item.slotLabel}-${item.productId}`}>
                  <button
                    type="button"
                    onClick={() => navigate(`/product/${item.productId}`)}
                    className="flex w-full items-center gap-3 py-3 text-left"
                  >
                    <span className="grid h-14 w-14 shrink-0 place-items-center overflow-hidden rounded-xl bg-surface-tint">
                      {item.imageUrl ? (
                        <img src={item.imageUrl} alt="" loading="lazy" className="h-full w-full object-contain p-1" />
                      ) : (
                        <ProductThumbnail className="h-full w-full bg-surface-tint [&>div]:scale-[0.65]" />
                      )}
                    </span>
                    <span className="min-w-0 flex-1">
                      {item.slotLabel && (
                        <span className="text-[11px] font-semibold text-primary-600">{item.slotLabel}</span>
                      )}
                      <span className="block truncate text-caption font-semibold">{item.name}</span>
                      <span className="flex gap-2 text-[11px] text-gray-400">
                        <span className="truncate">{item.brand}</span>
                        {won(item.price) && <span className="shrink-0 tabular-nums">{won(item.price)}</span>}
                      </span>
                    </span>
                    {item.score != null && (
                      <span className="shrink-0 text-caption font-semibold tabular-nums text-primary-600">
                        {item.score}점
                      </span>
                    )}
                  </button>
                </li>
              ))}
            </ul>
          </>
        )}
      </section>

      {state === "ready" && set && (
        <div
          className="fixed bottom-0 left-1/2 z-20 w-full max-w-[430px] -translate-x-1/2 bg-white px-5 pt-3"
          style={{ paddingBottom: "max(24px, env(safe-area-inset-bottom))" }}
        >
          {confirming ? (
            <>
              <p className="text-center text-caption text-gray-400">
                세트와 구성 제품 찜이 함께 지워지고 되돌릴 수 없어요.
              </p>
              <div className="mt-2 grid grid-cols-2 gap-2">
                <button
                  type="button"
                  onClick={() => setConfirming(false)}
                  className="h-12 rounded-xl border border-gray-200 text-body2"
                >
                  취소
                </button>
                <button
                  type="button"
                  onClick={() => void remove()}
                  disabled={removing}
                  className="h-12 rounded-xl bg-danger-600 text-body2 font-semibold text-white disabled:opacity-60"
                >
                  {removing ? "해제하는 중" : "찜 해제"}
                </button>
              </div>
            </>
          ) : (
            <button
              type="button"
              onClick={() => setConfirming(true)}
              className="h-12 w-full rounded-xl border border-gray-200 text-body2"
            >
              세트 찜 해제
            </button>
          )}
          {removeError && (
            <p role="alert" className="mt-2 text-center text-[11px] text-danger-700">
              {removeError}
            </p>
          )}
        </div>
      )}
    </AppLayout>
  );
}
