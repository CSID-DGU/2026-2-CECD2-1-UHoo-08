import { api } from "../lib/api";

interface ApiResponse<T> {
  success: boolean;
  data: T;
}

export interface WishlistProduct {
  id: string;
  name: string;
  brand: string;
  imageUrl: string | null;
  currentPrice: number | null;
  lowestPrice: number | null;
  category: string;
}

export interface WishlistItem {
  wishlistId: string;
  product: WishlistProduct;
  matchScore: number | null;
  createdAt: string;
}

export interface WishlistListData {
  wishlists: WishlistItem[];
  total: number;
}

export const getWishlists = () =>
  api.get<ApiResponse<WishlistListData>>("/wishlists");

export const addWishlist = (productId: string) =>
  api.post<ApiResponse<{ wishlistId: string }>>("/wishlists", { productId });

/** 찜한 예산 세트 (BE WishlistSetResponse). 찜한 때의 이름 · 설명 · 합계와 구성 제품을 남긴다 */
export interface WishlistSet {
  setId: string;
  jobId: string;
  bundleIndex: number;
  label: string;
  description: string | null;
  /** 세트를 찾을 때 쓴 검색 문장 */
  rawQuery: string | null;
  totalPrice: number;
  budget: number | null;
  remaining: number | null;
  totalScore: number;
  itemCount: number;
  createdAt: string;
  /** 칸 순서대로 */
  items: {
    productId: string;
    name: string;
    brand: string;
    imageUrl: string | null;
    slotLabel: string | null;
    price: number | null;
    score: number | null;
  }[];
}

/** 예산 세트의 한 조합을 세트로 찜한다. 같은 조합을 이미 찜했으면 있던 세트를 돌려준다 */
export const addWishlistSet = (jobId: string, bundleIndex: number) =>
  api.post<ApiResponse<WishlistSet>>("/wishlists/sets", { jobId, bundleIndex });

/** 찜한 세트 목록. 최근에 찜한 순 */
export const getWishlistSets = () =>
  api.get<ApiResponse<{ sets: WishlistSet[]; total: number }>>("/wishlists/sets");

/** 찜한 세트 하나. 없거나 내 것이 아니면 404 NOT_FOUND */
export const getWishlistSet = (setId: string) =>
  api.get<ApiResponse<WishlistSet>>(`/wishlists/sets/${encodeURIComponent(setId)}`);

/** 세트 찜 해제. 구성 제품까지 함께 지운다 */
export const deleteWishlistSet = (setId: string) =>
  api.delete<ApiResponse<unknown>>(`/wishlists/sets/${encodeURIComponent(setId)}`);

export const deleteWishlist = (wishlistId: string) =>
  api.delete<ApiResponse<unknown>>(`/wishlists/${wishlistId}`);
