import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, Clock } from "lucide-react";
import { getProductCompatibility, type ProductCompatibility } from "../../api/homeApi";
import { josa } from "../../lib/format";

/**
 * 이 제품을 지금 쓰는 보유 제품과 같이 써도 되는지.
 *
 * 괜찮으면(OK) 아무것도 그리지 않는다. 판정 규칙이 아직 준비 중이라 OK 가 실제 판정이
 * 아닐 수 있어서, "같이 써도 괜찮아요"라고 단정하지 않는다.
 */
export function CompatibilityNotice({ productId }: { productId: string }) {
  const [result, setResult] = useState<{ id: string; value: ProductCompatibility } | null>(null);

  useEffect(() => {
    let active = true;
    getProductCompatibility(productId)
      .then(({ data }) => {
        if (active) setResult({ id: productId, value: data });
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [productId]);

  const value = result?.id === productId ? result.value : null;
  if (!value || value.level === "OK" || !value.pairs.length) return null;

  const avoid = value.level === "AVOID";
  const first = value.pairs[0];
  return (
    <section
      aria-labelledby="compatibility-title"
      className={`mt-6 rounded-2xl p-4 ${avoid ? "bg-danger-50" : "bg-warn-50"}`}
    >
      <div className="flex items-start gap-2">
        {avoid ? (
          <AlertTriangle aria-hidden="true" className="mt-0.5 h-4 w-4 shrink-0 text-danger-600" />
        ) : (
          <Clock aria-hidden="true" className="mt-0.5 h-4 w-4 shrink-0 text-warn-600" />
        )}
        <div className="min-w-0 flex-1">
          <h2 id="compatibility-title" className={`text-sm font-semibold ${avoid ? "text-danger-700" : "text-warn-700"}`}>
            {value.bannerText ?? (avoid ? "쓰는 제품과 같이 쓰지 마세요" : "쓰는 제품과 시간을 나눠 쓰세요")}
          </h2>
          <p className={`mt-1 text-[11px] leading-5 ${avoid ? "text-danger-700" : "text-warn-700"}`}>
            {first.userProductName}{josa(first.userProductName, "과", "와")} 함께 쓰면 {first.title}
            {value.pairs.length > 1 && ` 외 ${value.pairs.length - 1}건`}
          </p>
        </div>
      </div>
      <div className="mt-2 flex justify-end">
        <Link
          to={`/product/${productId}/compatibility`}
          className="flex min-h-9 items-center rounded-lg bg-white px-3 text-[11px] font-semibold text-gray-500"
        >
          자세히
        </Link>
      </div>
    </section>
  );
}
