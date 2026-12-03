import { Package } from "lucide-react";
import type { AlternativeItem, SimilarUserProduct } from "../../api/recommendationQueryApi";
import { won as formatWon } from "../../lib/format";

const won = (value: number | null) => formatWon(value, "가격 정보 없음");

function RelatedImage({ url, className }: { url?: string | null; className: string }) {
  return (
    <div className={`grid place-items-center overflow-hidden bg-primary-50 ${className}`}>
      {url ? (
        <img src={url} alt="" loading="lazy" className="h-full w-full object-contain" />
      ) : (
        <Package aria-hidden="true" className="h-6 w-6 text-primary-300" strokeWidth={1.5} />
      )}
    </div>
  );
}

/** 보고서의 '나와 비슷한 사람들은?'. 두 칸 카드로 그린다. 제품이 없으면 그리지 않는다. */
export function SimilarUserGrid({
  products,
  onOpen,
}: {
  products: SimilarUserProduct[];
  onOpen: (productId: string) => void;
}) {
  if (!products.length) return null;
  return (
    <section className="mt-6" aria-label="나와 비슷한 사람들은?">
      <h2 className="text-base font-semibold text-slate-800">나와 비슷한 사람들은?</h2>
      <p className="mt-1 text-caption text-slate-500">비슷한 피부 타입의 실제 만족 제품이에요. 쓰시는 제품은 뺐어요</p>
      <ul className="mt-3 grid grid-cols-2 gap-2.5">
        {products.map((product) => (
          <li key={product.productId} className="min-w-0">
            <button
              type="button"
              onClick={() => onOpen(product.productId)}
              className="block h-full w-full overflow-hidden rounded-xl border border-slate-200 bg-white text-left"
            >
              <RelatedImage url={product.imageUrl} className="h-[88px] w-full" />
              <div className="p-3">
                <p className="truncate text-body2 font-semibold text-slate-800">{product.name}</p>
                <p className="mt-0.5 truncate text-caption text-slate-500">{product.brand}</p>
                <p className="mt-1 text-body2 font-semibold tabular-nums text-slate-800">{won(product.price)}</p>
              </div>
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}

/** 보고서의 '유사한 대체 상품'. 찾지 못했으면 빈 자리 대신 안내를 보여준다. */
export function AlternativeList({
  products,
  onOpen,
}: {
  products: AlternativeItem[];
  onOpen: (productId: string) => void;
}) {
  return (
    <section className="mt-6" aria-label="유사한 대체 상품">
      <h2 className="text-base font-semibold text-slate-800">유사한 대체 상품</h2>
      {products.length === 0 ? (
        <p className="mt-2 text-caption text-slate-500">지금은 비슷한 대체 상품을 찾지 못했어요</p>
      ) : (
        <>
          <p className="mt-1 text-caption text-slate-500">성분과 특징이 비슷한 다른 선택지예요</p>
          <ul className="mt-3 grid gap-2.5">
            {products.map((product) => (
              <li key={product.productId} className="min-w-0">
                <button
                  type="button"
                  onClick={() => onOpen(product.productId)}
                  className="flex w-full items-center gap-3 rounded-xl border border-slate-200 bg-white p-3 text-left"
                >
                  <RelatedImage url={product.imageUrl} className="h-12 w-12 shrink-0 rounded-xl" />
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-body2 font-semibold text-slate-800">{product.name}</p>
                    <p className="truncate text-caption text-primary-600">
                      {[product.similarity != null ? `유사도 ${Math.round(product.similarity)}%` : null, product.brand]
                        .filter(Boolean)
                        .join(" · ")}
                    </p>
                    <p className="mt-0.5 text-body2 font-semibold tabular-nums text-slate-800">{won(product.price)}</p>
                  </div>
                </button>
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  );
}
