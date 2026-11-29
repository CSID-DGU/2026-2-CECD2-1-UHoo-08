import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { AlertCircle, Check, ChevronRight, Droplets, Sun, Wind } from "lucide-react";
import { RecentlyViewed } from "./RecentlyViewed";
import {
  getEnvironmentSummary,
  getRoutineCheck,
  getTrendProducts,
  type EnvironmentSummary,
  type RoutineCheck,
  type TrendProducts,
} from "../../api/homeApi";
import { apiErrorCode } from "../../api/recommendationQueryApi";
import { ProductThumbnail } from "../common/ProductThumbnail";

const won = (value: number | null) =>
  value == null ? null : `${value.toLocaleString("ko-KR")}원`;

export function HomeOverview() {
  const navigate = useNavigate();
  // BE 홈 카드. 실패해도 홈은 그대로 보이게 각각 따로 받는다.
  // 환경: 최근 4주 누적. 지역이 없으면 지역부터 고르게 한다.
  const [summary, setSummary] = useState<EnvironmentSummary | "no-region" | "error" | null>(null);
  const [summaryAttempt, setSummaryAttempt] = useState(0);
  // null: 불러오는 중, "error": 실패
  const [routine, setRoutine] = useState<RoutineCheck | "error" | null>(null);
  // null: 불러오는 중, "error": 실패. 빈 목록은 성공했지만 집계가 없다는 뜻이다.
  const [trends, setTrends] = useState<TrendProducts | "error" | null>(null);
  const [trendLimit, setTrendLimit] = useState(10);
  const [trendAttempt, setTrendAttempt] = useState(0);

  useEffect(() => {
    let active = true;
    getEnvironmentSummary()
      .then(({ data }) => {
        if (active) setSummary(data);
      })
      .catch((error) => {
        if (active) setSummary(apiErrorCode(error) === "REGION_NOT_SET" ? "no-region" : "error");
      });
    return () => {
      active = false;
    };
  }, [summaryAttempt]);

  useEffect(() => {
    let active = true;
    getRoutineCheck()
      .then(({ data }) => {
        if (active) setRoutine(data);
      })
      .catch(() => {
        if (active) setRoutine("error");
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    let active = true;
    getTrendProducts(trendLimit)
      .then(({ data }) => {
        if (active) setTrends(Array.isArray(data?.items) ? data : "error");
      })
      .catch(() => {
        if (active) setTrends("error");
      });
    return () => {
      active = false;
    };
  }, [trendAttempt, trendLimit]);

  return (
    <div className="mt-5 space-y-3">
      <EnvironmentCard
        value={summary}
        onOpen={() => navigate("/environment")}
        onRecommend={() => navigate("/environment/recommend")}
        onRetry={() => {
          setSummary(null);
          setSummaryAttempt((value) => value + 1);
        }}
      />

      <section
        className="rounded-2xl border border-gray-100 bg-white p-3"
        aria-labelledby="home-routine"
      >
        <div className="flex items-center justify-between gap-2">
          <h2 id="home-routine" className="text-sm font-semibold text-gray-500">
            내 루틴 점검
          </h2>
          {routine && routine !== "error" && (
            <span className="text-[11px] text-gray-400">
              쓰시는 제품 {routine.productCount}개
            </span>
          )}
        </div>
        {routine === null ? (
          <p role="status" className="mt-2 text-xs text-gray-400">
            루틴을 점검하고 있어요
          </p>
        ) : routine === "error" ? (
          <p className="mt-2 text-xs text-gray-400">루틴 점검 결과를 불러오지 못했어요.</p>
        ) : routine.checked ? (
          <RoutineSummary routine={routine} onOpen={() => navigate("/routine-check")} />
        ) : (
          <p className="mt-2 text-xs leading-relaxed text-gray-400">
            {routine.productCount
              ? "쓰고 있는 제품끼리 같이 써도 되는지 곧 점검해 드려요."
              : "쓰고 있는 제품을 등록하면 같이 써도 되는지 점검해 드려요."}
          </p>
        )}
        <button
          type="button"
          onClick={() => navigate("/my/products")}
          className="mt-3 flex w-full items-center justify-between rounded-xl bg-primary-50 p-3 text-xs font-medium text-primary-600"
        >
          내 제품 관리 <ChevronRight className="h-4 w-4" />
        </button>
      </section>

      <RecentlyViewed />
      <section className="pt-2" aria-labelledby="home-trending">
        <div className="flex items-end justify-between gap-2">
          <h2 id="home-trending" className="text-sm font-semibold text-gray-500">
            요즘 뜨는 제품
          </h2>
          {trends && trends !== "error" && trends.items.length >= trendLimit && trendLimit < 20 && (
            <button
              type="button"
              onClick={() => setTrendLimit(20)}
              className="min-h-8 text-[11px] text-primary-600"
            >
              더보기
            </button>
          )}
        </div>
        {trends && trends !== "error" && (
          <p className="mt-0.5 text-[11px] text-gray-300">
            최근 {trends.periodDays}일 동안 사람들이 많이 찾은 순서예요
          </p>
        )}
        {trends === null ? (
          <p role="status" className="mt-2 rounded-2xl bg-gray-50 px-4 py-5 text-center text-[11px] text-gray-300">
            인기 제품을 불러오고 있어요
          </p>
        ) : trends === "error" ? (
          <div className="mt-2 rounded-2xl bg-gray-50 px-4 py-4 text-center text-[11px] text-gray-300">
            <p>인기 제품을 불러오지 못했어요.</p>
            <button
              type="button"
              className="mt-1 p-2 text-primary-600"
              onClick={() => {
                setTrends(null);
                setTrendAttempt((value) => value + 1);
              }}
            >
              다시 불러오기
            </button>
          </div>
        ) : trends.items.length ? (
          <ul className="-mx-5 mt-2 flex gap-3 overflow-x-auto px-5 pb-1 scrollbar-none">
            {trends.items.map((item) => (
              <li key={item.productId} className="w-[112px] shrink-0">
                <button
                  type="button"
                  onClick={() => navigate(`/product/${item.productId}`)}
                  className="block w-full text-left"
                >
                  <div className="relative grid aspect-square place-items-center overflow-hidden rounded-xl bg-surface-tint">
                    <span className="absolute left-2 top-1.5 text-[11px] font-semibold text-slate-500">{item.rank}</span>
                    {item.imageUrl ? (
                      <img src={item.imageUrl} alt="" loading="lazy" className="h-full w-full object-contain p-2" />
                    ) : (
                      <ProductThumbnail className="h-full w-full bg-surface-tint" />
                    )}
                  </div>
                  <p className="mt-1.5 truncate text-[11px] text-gray-400">{item.brand}</p>
                  <p className="line-clamp-2 text-[11px] font-medium leading-4 text-gray-500">{item.name}</p>
                  {won(item.price) && (
                    <p className="mt-0.5 text-xs font-semibold tabular-nums text-gray-500">{won(item.price)}</p>
                  )}
                  {item.interestChangePct != null && item.interestChangePct > 0 && (
                    <p className="mt-0.5 text-[11px] text-primary-600">관심 {item.interestChangePct}% ↑</p>
                  )}
                </button>
              </li>
            ))}
          </ul>
        ) : (
          <div className="mt-2 rounded-2xl border border-gray-100 bg-gray-50 px-4 py-5 text-center">
            <p className="text-[11px] text-gray-300">
              아직 집계된 인기 제품 정보가 없어요.
            </p>
          </div>
        )}
      </section>
    </div>
  );
}

/** 최근 4주 누적 환경과, 그 환경에 필요한데 지금 루틴에 비어 있는 조건. */
function EnvironmentCard({
  value,
  onOpen,
  onRecommend,
  onRetry,
}: {
  value: EnvironmentSummary | "no-region" | "error" | null;
  onOpen: () => void;
  onRecommend: () => void;
  onRetry: () => void;
}) {
  const summary = value && typeof value === "object" ? value : null;
  const stats = summary?.stats;
  const missing = summary?.conditions.filter((condition) => !condition.covered) ?? [];
  const covered = summary?.conditions.filter((condition) => condition.covered) ?? [];
  return (
    <section
      className="rounded-2xl border border-primary-200 bg-white p-3"
      aria-labelledby="home-environment"
    >
      <button
        type="button"
        onClick={onOpen}
        aria-label="요즘 지내는 환경 자세히 보기"
        className="flex w-full items-start justify-between gap-2 text-left"
      >
        <div>
          <h2 id="home-environment" className="text-sm font-semibold text-primary-600">
            요즘 지내는 환경
          </h2>
          <p className="mt-0.5 text-[11px] text-gray-300">
            {summary ? `${summary.regionName} · 최근 4주 누적` : "최근 4주 누적"}
          </p>
        </div>
        <span className="flex items-center gap-0.5 rounded-md bg-primary-50 px-2 py-1 text-[11px] text-primary-600">
          매일 1회 갱신 <ChevronRight aria-hidden="true" className="h-3 w-3" />
        </span>
      </button>

      {value === null ? (
        <p role="status" className="py-6 text-center text-[11px] text-gray-300">
          환경 정보를 불러오고 있어요
        </p>
      ) : value === "no-region" ? (
        <button
          type="button"
          onClick={onOpen}
          className="mt-3 flex w-full items-center justify-between rounded-xl bg-surface-tint p-3 text-left text-[11px] text-primary-700"
        >
          지역을 설정하면 최근 4주 환경과 필요한 제품을 정리해 드려요
          <ChevronRight aria-hidden="true" className="h-3.5 w-3.5 shrink-0" />
        </button>
      ) : value === "error" ? (
        <div className="py-4 text-center text-[11px] text-gray-300">
          <p>환경 정보를 불러오지 못했어요.</p>
          <button type="button" className="mt-2 p-2 text-primary-600" onClick={onRetry}>
            다시 불러오기
          </button>
        </div>
      ) : (
        <>
          <div className="mt-2 grid grid-cols-3 gap-2">
            {[
              { label: "자외선 6+", value: stats ? `${stats.uvHighDays}일` : "—", Icon: Sun },
              { label: "미세먼지 나쁨", value: stats ? `${stats.dustBadDays}일` : "—", Icon: Wind },
              {
                label: "평균 습도",
                value: stats?.avgHumidity != null ? `${stats.avgHumidity}%` : "—",
                Icon: Droplets,
              },
            ].map(({ label, value: text, Icon }) => (
              <div key={label} className="rounded-xl bg-surface-tint px-1 py-2 text-center">
                <Icon className="mx-auto mb-1 h-4 w-4 text-primary-400" aria-hidden="true" />
                <p className="text-[11px] text-gray-400">{label}</p>
                <p className="mt-0.5 text-base font-bold tabular-nums text-gray-500">{text}</p>
              </div>
            ))}
          </div>
          <div className="mt-3 border-t border-dashed border-line-tint pt-3">
            <p className="text-[11px] font-semibold text-gray-500">지금 루틴에 비어 있는 것</p>
            {!summary?.recommendationAvailable || !summary.conditions.length ? (
              <p className="mt-1.5 text-[11px] text-gray-300">아직 분석 전이에요. 하루 한 번 정리돼요.</p>
            ) : (
              <div className="mt-1.5 flex items-center justify-between gap-2">
                <div className="flex flex-wrap gap-1">
                  {missing.map((condition) => (
                    <span key={condition.key} className="rounded-md bg-warn-50 px-1.5 py-0.5 text-[11px] text-warn-600">
                      {condition.label}
                    </span>
                  ))}
                  {covered.map((condition) => (
                    <span key={condition.key} className="flex items-center gap-0.5 rounded-md bg-ok-50 px-1.5 py-0.5 text-[11px] text-ok-700">
                      {condition.label}
                      <Check aria-hidden="true" className="h-3 w-3" />
                    </span>
                  ))}
                </div>
                {missing.length > 0 ? (
                  <button
                    type="button"
                    onClick={onRecommend}
                    className="flex shrink-0 items-center gap-0.5 py-1 text-[11px] font-semibold text-primary-600"
                  >
                    채울 제품 보기 <ChevronRight aria-hidden="true" className="h-3 w-3" />
                  </button>
                ) : (
                  <span className="shrink-0 text-[11px] text-ok-700">다 채우고 있어요</span>
                )}
              </div>
            )}
          </div>
        </>
      )}
    </section>
  );
}

/** 쓰는 제품끼리의 궁합 점검 결과. 같이 쓰면 안 되는 쌍을 먼저 보여준다. */
function RoutineSummary({ routine, onOpen }: { routine: RoutineCheck; onOpen: () => void }) {
  const worst =
    routine.pairs.find((pair) => pair.level === "AVOID") ??
    routine.pairs.find((pair) => pair.level === "SEPARATE");
  return (
    <div className="mt-2">
      <div className="flex flex-wrap gap-1.5">
        {[
          { label: "괜찮아요", value: routine.counts.ok, tone: "bg-ok-50 text-ok-700" },
          { label: "나눠 쓰기", value: routine.counts.separate, tone: "bg-warn-50 text-warn-600" },
          { label: "피하기", value: routine.counts.avoid, tone: "bg-danger-50 text-danger-600" },
        ].map((item) => (
          <span key={item.label} className={`rounded-md px-2 py-1 text-[11px] font-semibold ${item.tone}`}>
            {item.label} {item.value}쌍
          </span>
        ))}
      </div>
      {worst ? (
        <button
          type="button"
          onClick={onOpen}
          className={`mt-2 flex w-full items-center gap-2 rounded-xl p-3 text-left ${worst.level === "AVOID" ? "bg-danger-50" : "bg-warn-50"}`}
        >
          <AlertCircle
            aria-hidden="true"
            className={`h-4 w-4 shrink-0 ${worst.level === "AVOID" ? "text-danger-600" : "text-warn-600"}`}
          />
          <span className="min-w-0 flex-1">
            <span className="block truncate text-xs font-semibold text-gray-500">
              {worst.a.name} × {worst.b.name}
            </span>
            <span className="block truncate text-[11px] text-gray-400">
              {worst.level === "AVOID" ? "같이 쓰지 마세요" : "시간대를 나눠 쓰세요"}
              {routine.replacement?.items.length ? " · 대신 쓸 제품을 골라뒀어요" : ""}
            </span>
          </span>
          <ChevronRight aria-hidden="true" className="h-4 w-4 shrink-0 text-gray-300" />
        </button>
      ) : (
        <button
          type="button"
          onClick={onOpen}
          className="mt-2 flex w-full items-center justify-between rounded-xl bg-ok-50 p-3 text-left text-[11px] text-ok-700"
        >
          같이 써도 괜찮은 조합이에요
          <ChevronRight aria-hidden="true" className="h-4 w-4" />
        </button>
      )}
      {routine.uncomparedCount > 0 && (
        <p className="mt-1.5 text-[11px] text-gray-300">
          성분 정보가 없어 {routine.uncomparedCount}개는 비교하지 못했어요
        </p>
      )}
    </div>
  );
}
