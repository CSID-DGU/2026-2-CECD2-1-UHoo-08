import { useEffect, useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { Package } from "lucide-react";
import { getProductDetail, recordProductView, type RecognizeResult } from "../../api/productApi";
import { PageHeader } from "../../components/common/PageHeader";
import AppLayout from "../../layouts/AppLayout";
import { beginSearchAnalysis, withDeadline } from "../../lib/searchAnalysis";

const START_TIMEOUT_MS = 30_000;

export function ProductRecognizePage() {
  const navigate = useNavigate();
  const { state } = useLocation() as {
    // next: 검색에서 찍었으면 "report"(바로 분석해 보고서로), 추천 흐름에서 왔으면 비어 있다.
    state: { result: RecognizeResult; next?: "report" } | null;
  };

  const result = state?.result;
  const toReport = state?.next === "report";

  const productId = result?.productId ?? null;
  const givenImageUrl = result?.imageUrl ?? null;
  const [detailImage, setDetailImage] = useState<{
    productId: string;
    url: string | null;
  } | null>(null);
  const [starting, setStarting] = useState(false);
  const [startError, setStartError] = useState("");
  // 화면이 다시 그려지기 전에 또 눌러도 한 번만 시작하고, 떠난 뒤 온 응답으로는 이동하지 않는다.
  const submitting = useRef(false);
  const mounted = useRef(true);
  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);
  const [failedUrl, setFailedUrl] = useState<string | null>(null);

  // 인식 응답에는 이미지가 없어서 제품 상세에서 가져온다.
  // 못 가져와도 확인은 할 수 있어야 하므로 오류는 띄우지 않고 아이콘을 둔다.
  useEffect(() => {
    if (!productId || givenImageUrl) return;
    let ignore = false;
    getProductDetail(productId)
      .then((res) => {
        if (!ignore) setDetailImage({ productId, url: res.data.imageUrl });
      })
      .catch(() => {});
    return () => {
      ignore = true;
    };
  }, [productId, givenImageUrl]);

  const foundUrl =
    givenImageUrl ||
    (detailImage?.productId === productId ? detailImage?.url : null);
  const imageUrl = foundUrl && foundUrl !== failedUrl ? foundUrl : null;

  /** 바로 분석을 시작한다. 시간이 초과돼 다시 눌러도 앞선 요청을 이어받아 분석이 겹치지 않는다. */
  async function startReport(id: string, name: string) {
    if (submitting.current) return;
    submitting.current = true;
    setStarting(true);
    setStartError("");
    // 상품 상세를 거치지 않으므로 최근 본 상품은 여기서 남긴다.
    recordProductView(id).catch(() => {});
    try {
      const { data } = await withDeadline(beginSearchAnalysis(name, id), START_TIMEOUT_MS);
      if (!mounted.current) return;
      navigate("/recommendation/loading", {
        state: { jobId: data.jobId, productName: name, productId: id },
      });
    } catch {
      if (mounted.current) {
        setStartError("분석을 시작하지 못했어요. 피부 프로필과 연결 상태를 확인하고 다시 시도해주세요.");
      }
    } finally {
      submitting.current = false;
      if (mounted.current) setStarting(false);
    }
  }

  function handleConfirm() {
    if (!result?.productId) return;
    if (toReport) {
      void startReport(result.productId, result.name);
      return;
    }
    navigate("/recommendation/extra-info", {
      state: { productId: result.productId },
    });
  }

  return (
    <AppLayout>
      <div className="flex h-screen flex-col overflow-hidden">
        <div className="flex-1 overflow-y-auto scrollbar-none">
      <section className="flex flex-col px-6 pb-8 pt-10">
        <PageHeader title="제품 확인" onBack={() => navigate(-1)} />

        <div className="mt-7">
          <h1 className="text-h2 text-gray-500">이 상품이 맞나요?</h1>
          <p className="mt-2 text-body2 text-gray-300">
            인식된 제품 정보를 확인해주세요
          </p>
        </div>

        {result ? (
          <div className="mt-6 overflow-hidden rounded-2xl border border-gray-200 bg-white">
            <div className="flex h-[180px] items-center justify-center bg-primary-50">
              {imageUrl ? (
                <img
                  src={imageUrl}
                  alt={result.name}
                  className="h-full w-full object-contain"
                  onError={() => setFailedUrl(imageUrl)}
                />
              ) : (
                <Package aria-hidden="true" className="h-12 w-12 text-primary-300" strokeWidth={1.5} />
              )}
            </div>
            <div className="p-5">
              <p className="text-caption text-gray-300">{result.brand}</p>
              <h2 className="mt-1 text-h3 text-gray-500">{result.name}</h2>
            </div>
          </div>
        ) : (
          <div className="mt-6 flex h-[260px] items-center justify-center rounded-2xl border border-gray-200 bg-gray-50">
            <p className="text-body2 text-gray-300">인식된 상품이 없어요</p>
          </div>
        )}

        <div className="mt-auto grid gap-3">
          {startError && (
            <p role="alert" className="mt-4 text-caption text-gray-400">
              {startError}
            </p>
          )}
          <button
            className="h-14 w-full rounded-xl bg-primary-600 text-body1 font-semibold text-white disabled:opacity-50"
            disabled={!result?.productId || starting}
            onClick={handleConfirm}
            type="button"
          >
            {starting ? "분석을 준비하고 있어요…" : startError ? "다시 시도" : "맞아요, 추천받기"}
          </button>
          <button
            className="h-12 w-full rounded-xl border border-gray-200 text-body2 text-gray-500"
            onClick={() => navigate(-1)}
            type="button"
          >
            다시 검색
          </button>
        </div>
      </section>
        </div>
      </div>
    </AppLayout>
  );
}
