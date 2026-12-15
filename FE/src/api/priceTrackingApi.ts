import { api } from "../lib/api";
import { apiErrorCode } from "./recommendationQueryApi";

interface ApiResponse<T> {
  success: boolean;
  data: T;
}

// ── 응답 타입 (백엔드 실제 구조) ─────────────────────────────────────────

export interface ProductInfo {
  id: string;
  name: string;
  brand: string;
  imageUrl: string | null;
}

export interface AchievedItem {
  trackingId: string;
  product: ProductInfo;
  targetPrice: number;
  currentLowestPrice: number | null;
  lowestStoreUrl: string | null;
}

export interface TrackingItem {
  trackingId: string;
  product: ProductInfo;
  targetPrice: number;
  currentLowestPrice: number | null;
  historicalLowest: number | null;
}

export interface AlertSettings {
  targetPriceAlert: boolean;
  weeklyReport: boolean;
}

export interface PriceTrackingListData {
  summary: {
    totalTracking: number;
    monthlySavings: number;
  };
  achieved: AchievedItem[];
  tracking: TrackingItem[];
  alertSettings: AlertSettings;
}

// ── 요청 타입 ────────────────────────────────────────────────────────────

export interface PriceTrackingCreateResponse {
  trackingId: string;
  productId: string;
  targetPrice: number;
  alertEnabled: boolean;
  createdAt: string;
}

export interface PriceTrackingDetail {
  trackingId: string;
  product: {
    id: string;
    name: string;
    brand: string;
    imageUrl: string | null;
  };
  stats: {
    originalPrice: number | null;
    currentLowestPrice: number | null;
    historicalLowest: number | null;
    changePercent: number | null;
    changeAmount: number | null;
  };
  targetPrice: number;
  alertEnabled: boolean;
  period: string;
  priceHistory: { date: string; price: number }[];
  stores: {
    storeName: string;
    price: number;
    isLowest: boolean;
    purchaseUrl: string | null;
  }[];
}

// ── API 함수 ─────────────────────────────────────────────────────────────

export const getTrackings = () =>
  api.get<ApiResponse<PriceTrackingListData>>("/price-trackings");

export const addTracking = (productId: string, targetPrice: number, alertEnabled: boolean) =>
  api.post<ApiResponse<PriceTrackingCreateResponse>>("/price-trackings", {
    productId,
    targetPrice,
    alertEnabled,
  });

export const deleteTracking = (trackingId: string) =>
  api.delete<ApiResponse<unknown>>(`/price-trackings/${trackingId}`);

export const updateTracking = (
  trackingId: string,
  body: { targetPrice?: number; alertEnabled?: boolean },
) => api.patch<ApiResponse<unknown>>(`/price-trackings/${trackingId}`, body);

export const getPriceTrackingDetail = (trackingId: string, period: string) =>
  api.get<ApiResponse<PriceTrackingDetail>>(`/price-trackings/${trackingId}?period=${period}`);

export const updateAlertSettings = (targetPriceAlert: boolean, weeklyReport: boolean) =>
  api.patch<ApiResponse<unknown>>("/price-trackings/alert-settings", {
    targetPriceAlert,
    weeklyReport,
  });

/** 추적 등록, 목표가 수정 실패를 화면에 보여줄 문장으로 바꾼다. 오류 본문은 { error: { code, message } } 모양이다 */
export function trackingErrorMessage(error: unknown, fallback: string): string {
  switch (apiErrorCode(error)) {
    case "ALREADY_TRACKING":
      return "이미 가격을 추적 중인 제품이에요. 가격 추적 목록에서 확인해 주세요.";
    case "TARGET_PRICE_TOO_HIGH":
      return "목표가는 현재 최저가보다 낮게 설정해 주세요.";
    case "PRODUCT_NOT_FOUND":
      return "제품 정보를 찾을 수 없어요.";
    case "SESSION_EXPIRED":
      return "다시 로그인해 주세요.";
    default:
      return fallback;
  }
}
