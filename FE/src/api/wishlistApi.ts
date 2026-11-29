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

/** 예산 세트의 한 조합을 세트로 찜한다. 같은 조합을 이미 찜했으면 있던 세트를 돌려준다 */
export const addWishlistSet = (jobId: string, bundleIndex: number) =>
  api.post<ApiResponse<{ setId: string; label: string; itemCount: number }>>(
    "/wishlists/sets",
    { jobId, bundleIndex },
  );

export const deleteWishlist = (wishlistId: string) =>
  api.delete<ApiResponse<unknown>>(`/wishlists/${wishlistId}`);
