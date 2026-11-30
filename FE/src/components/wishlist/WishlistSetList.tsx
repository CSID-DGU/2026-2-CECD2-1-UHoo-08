import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ChevronRight } from "lucide-react";
import { getWishlistSets, type WishlistSet } from "../../api/wishlistApi";
import { won } from "../../lib/format";

/**
 * 찜한 예산 세트 목록. 찜 목록 화면의 폴더 아래에 둔다.
 * 세트는 일반 찜과 따로 저장되므로(POST /wishlists/sets) 여기서 따로 받는다.
 * 하나도 없으면 아무것도 그리지 않는다.
 */
export function WishlistSetList() {
  const navigate = useNavigate();
  const [sets, setSets] = useState<WishlistSet[] | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let active = true;
    getWishlistSets()
      .then(({ data }) => {
        if (active) setSets(Array.isArray(data?.sets) ? data.sets : []);
      })
      .catch(() => {
        if (active) setFailed(true);
      });
    return () => {
      active = false;
    };
  }, []);

  if (failed) {
    return <p className="mt-8 text-caption text-gray-300">찜한 세트를 불러오지 못했어요.</p>;
  }
  if (!sets?.length) return null;

  return (
    <section className="mt-8" aria-labelledby="wishlist-sets-title">
      <div className="flex items-end justify-between">
        <h2 id="wishlist-sets-title" className="text-body1 text-gray-500">
          찜한 세트
        </h2>
        <span className="text-caption text-gray-300">{sets.length}개</span>
      </div>
      <ul className="mt-3 divide-y divide-gray-100 rounded-2xl border border-gray-100 bg-white">
        {sets.map((set) => (
          <li key={set.setId}>
            <button
              type="button"
              onClick={() => navigate(`/wishlist/sets/${set.setId}`)}
              className="flex w-full items-center gap-3 px-4 py-3.5 text-left"
            >
              <span className="min-w-0 flex-1">
                <span className="flex items-baseline gap-2">
                  <span className="text-body2 font-semibold text-gray-500">{set.label}</span>
                  <span className="text-caption tabular-nums text-gray-500">{won(set.totalPrice)}</span>
                </span>
                {set.description && (
                  <span className="mt-0.5 block truncate text-[11px] text-gray-400">{set.description}</span>
                )}
                <span className="mt-1 block truncate text-[11px] text-gray-300">
                  {set.items.map((item) => item.name).join(", ")}
                </span>
              </span>
              <ChevronRight aria-hidden="true" className="h-4 w-4 shrink-0 text-gray-300" />
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
