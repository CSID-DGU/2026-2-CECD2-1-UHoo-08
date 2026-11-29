import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { CheckCircle2, MapPin } from "lucide-react";
import {
  getEnvironmentSummary,
  getHomeEnvironmentRecommendation,
  type EnvironmentRecommendation,
  type EnvironmentSummary,
} from "../../api/homeApi";
import { apiErrorCode } from "../../api/recommendationQueryApi";
import { recordProductView } from "../../api/productApi";
import AppLayout from "../../layouts/AppLayout";
import { BottomNav } from "../../components/common/BottomNav";
import { PageHeader } from "../../components/common/PageHeader";
import { SearchProductCard } from "../../components/search/SearchProductCard";

type LoadState = "loading" | "ready" | "no-region" | "error";

/**
 * 환경 기반 추천 (시안 15).
 *
 * 최근 4주 환경(GET /environment/summary)과, 그 환경이 요구하는데 지금 루틴에 빠진 조건을
 * 채울 제품(GET /home/recommendations/environment)을 보여준다. 추천은 서버가 하루 한 번
 * 미리 계산해 두므로, 아직 계산 전(NOT_READY)이거나 다 채워져 있으면(FULLY_COVERED) 목록이 없다.
 */
export function EnvironmentRecommendPage() {
  const navigate = useNavigate();
  const [state, setState] = useState<LoadState>("loading");
  const [summary, setSummary] = useState<EnvironmentSummary | null>(null);
  const [reco, setReco] = useState<EnvironmentRecommendation | null>(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let active = true;
    Promise.all([
      getEnvironmentSummary(),
      getHomeEnvironmentRecommendation(),
    ])
      .then(([summaryResponse, recoResponse]) => {
        if (!active) return;
        setSummary(summaryResponse.data);
        setReco(recoResponse.data);
        setState("ready");
      })
      .catch((error) => {
        if (!active) return;
        setState(apiErrorCode(error) === "REGION_NOT_SET" ? "no-region" : "error");
      });
    return () => {
      active = false;
    };
  }, [attempt]);

  const stats = summary?.stats;
  const items = reco?.result?.items ?? [];
  const missing = reco?.missingConditions ?? [];
  const covered = reco?.coveredConditions ?? [];

  return (
    <AppLayout>
      <section className="min-h-screen bg-white px-5 pb-36 pt-10 text-slate-800">
        <PageHeader title="환경 기반 추천" onBack={() => navigate(-1)} />

        {state === "loading" && (
          <p role="status" className="mt-16 text-center text-caption text-slate-500">
            환경에 맞는 제품을 불러오고 있어요
          </p>
        )}

        {state === "error" && (
          <div role="alert" className="mt-16 text-center">
            <p className="text-body2 text-slate-500">추천을 불러오지 못했어요.</p>
            <button
              type="button"
              onClick={() => {
                setState("loading");
                setAttempt((value) => value + 1);
              }}
              className="mt-3 min-h-10 text-caption font-semibold text-primary-600"
            >
              다시 불러오기
            </button>
          </div>
        )}

        {state === "no-region" && (
          <div className="mt-8 rounded-2xl border border-primary-200 bg-surface-tint p-4">
            <p className="text-sm font-semibold text-primary-900">지역을 먼저 설정해 주세요</p>
            <p className="mt-1 text-xs leading-5 text-slate-600">
              지역을 알려주시면 최근 4주 환경을 보고 지금 루틴에 비어 있는 제품을 골라드려요.
            </p>
            <button
              type="button"
              onClick={() => navigate("/environment")}
              className="mt-3 flex min-h-10 items-center gap-1 rounded-lg bg-primary-200 px-4 text-xs font-semibold text-primary-900"
            >
              <MapPin aria-hidden="true" className="h-3.5 w-3.5" /> 지역 고르기
            </button>
          </div>
        )}

        {state === "ready" && (
          <>
            <div className="mt-6 rounded-2xl border border-primary-150 bg-primary-50 p-4">
              <p className="text-caption font-semibold text-primary-700">
                최근 4주 환경을 근거로 골랐어요
              </p>
              <div className="mt-3 grid grid-cols-3 gap-2">
                {[
                  { label: "자외선 높은 날", value: stats ? `${stats.uvHighDays}일` : "—" },
                  { label: "미세먼지 나쁜 날", value: stats ? `${stats.dustBadDays}일` : "—" },
                  {
                    label: "평균 습도",
                    value: stats?.avgHumidity != null ? `${stats.avgHumidity}%` : "—",
                  },
                ].map((item) => (
                  <div key={item.label} className="rounded-xl bg-white px-1 py-2.5 text-center">
                    <p className="text-[11px] text-slate-500">{item.label}</p>
                    <p className="mt-0.5 text-base font-bold tabular-nums text-slate-800">
                      {item.value}
                    </p>
                  </div>
                ))}
              </div>
            </div>

            {reco?.state === "NOT_READY" && (
              <div className="mt-6 rounded-xl bg-slate-50 px-4 py-6 text-center">
                <p className="text-body2 font-semibold text-slate-700">아직 분석 전이에요</p>
                <p className="mt-1 text-[11px] text-slate-500">
                  환경에 맞는 제품은 하루 한 번 정리돼요. 내일 다시 확인해 주세요.
                </p>
              </div>
            )}

            {reco?.state === "FULLY_COVERED" && (
              <div className="mt-6 rounded-xl bg-ok-50 px-4 py-5">
                <p className="flex items-center gap-1.5 text-body2 font-semibold text-ok-700">
                  <CheckCircle2 aria-hidden="true" className="h-4 w-4" />
                  지금 쓰는 제품으로 다 채우고 있어요
                </p>
                <ul className="mt-2 grid gap-1 text-[11px] text-slate-600">
                  {covered.map((condition) => (
                    <li key={condition.key}>
                      {condition.label}
                      {condition.coveredBy && ` · ${condition.coveredBy}`}
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {reco?.state === "READY" && (
              <>
                <h2 className="mt-6 text-body2 font-semibold">
                  지금 루틴에 비어 있는 조건으로 찾았어요
                </h2>
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {missing.map((condition) => (
                    <span
                      key={condition.key}
                      className="rounded-lg bg-primary-50 px-2.5 py-1 text-caption font-semibold text-primary-700"
                    >
                      {condition.label}
                    </span>
                  ))}
                  {covered.map((condition) => (
                    <span
                      key={condition.key}
                      className="rounded-lg bg-slate-100 px-2.5 py-1 text-caption text-slate-400 line-through"
                    >
                      {condition.label}
                    </span>
                  ))}
                </div>
                {covered.length > 0 && (
                  <p className="mt-2 text-[11px] leading-5 text-slate-500">
                    {covered
                      .map((condition) =>
                        condition.coveredBy
                          ? `${condition.label}은 쓰시는 ${condition.coveredBy}로 채워져 있어서`
                          : `${condition.label}은 이미 채워져 있어서`,
                      )
                      .join(", ")}{" "}
                    뺐어요
                  </p>
                )}

                <div className="mt-5 flex items-end justify-between">
                  <h2 className="text-body2 font-semibold">환경과 피부를 같이 본 순서예요</h2>
                  <span className="text-xs text-slate-500">총 {items.length}개 결과</span>
                </div>
                {items.length ? (
                  <div className="mt-3 grid grid-cols-2 gap-x-3 gap-y-5">
                    {items.map((item, index) => (
                      <SearchProductCard
                        key={item.productId}
                        product={{
                          productId: item.productId,
                          name: item.name,
                          brand: item.brand,
                          category: "",
                          imageUrl: item.imageUrl,
                          originalPrice: item.price,
                          matchScore: item.totalScore ?? Number.NaN,
                        }}
                        rank={index + 1}
                        rankLabel={null}
                        personalization={item.totalScore}
                        reason={item.reason}
                        badges={item.badges}
                        onOpen={() => {
                          recordProductView(item.productId).catch(() => {});
                          navigate(`/product/${item.productId}`);
                        }}
                      />
                    ))}
                  </div>
                ) : (
                  <p className="mt-4 rounded-xl bg-slate-50 px-4 py-6 text-center text-[11px] text-slate-500">
                    조건에 맞는 제품을 아직 찾지 못했어요.
                  </p>
                )}
              </>
            )}

            <p className="mt-8 text-center text-[11px] text-slate-400">
              환경 데이터는 기상청·에어코리아 공개 자료예요
            </p>
          </>
        )}
      </section>
      <BottomNav />
    </AppLayout>
  );
}
