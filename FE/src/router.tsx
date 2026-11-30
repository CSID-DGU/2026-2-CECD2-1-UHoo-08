import { createBrowserRouter, Navigate } from "react-router-dom";
import { AuthGuard } from "./components/common/AuthGuard";
import { LoginPage } from "./pages/auth/LoginPage";
import { KakaoCallbackPage } from "./pages/auth/KakaoCallbackPage";
import { GoogleCallbackPage } from "./pages/auth/GoogleCallbackPage";
import { IntroPage } from "./pages/onboarding/IntroPage";
import { ProfileSetupPage } from "./pages/onboarding/ProfileSetupPage";
import { PreferenceSetupPage } from "./pages/onboarding/PreferenceSetupPage";
import { KnownProductSetupPage } from "./pages/onboarding/KnownProductSetupPage";
import { PhotoRegisterPage } from "./pages/onboarding/PhotoRegisterPage";
import { ProductSearchSetupPage } from "./pages/onboarding/ProductSearchSetupPage";
import { SearchEmptyPage } from "./pages/onboarding/SearchEmptyPage";
import { OnboardingCompletePage } from "./pages/onboarding/OnboardingCompletePage";
import { HomePage } from "./pages/home/HomePage";
import { EnvironmentPage } from "./pages/home/EnvironmentPage";
import { EnvironmentRecommendPage } from "./pages/home/EnvironmentRecommendPage";
import { SearchResultPage } from "./pages/search/SearchResultPage";
import { ProductDetailPage } from "./pages/product/ProductDetailPage";
import { CompatibilityPage } from "./pages/product/CompatibilityPage";
import { RoutineCheckPage } from "./pages/home/RoutineCheckPage";
import { ProductRecognizePage } from "./pages/product/ProductRecognizePage";
import { NotificationPage } from "./pages/notification/NotificationPage";
import { NfcScanPage } from "./pages/recommendation/NfcScanPage";
import { ExtraInfoPage } from "./pages/recommendation/ExtraInfoPage";
import { RecommendationLoadingPage } from "./pages/recommendation/RecommendationLoadingPage";
import { RecommendationResultPage } from "./pages/recommendation/RecommendationResultPage";
import { MyPage } from "./pages/my/MyPage";
import { ProfileEditPage } from "./pages/my/ProfileEditPage";
import { SkinInfoEditPage } from "./pages/my/SkinInfoEditPage";
import { SettingsPage } from "./pages/my/SettingsPage";
import { FavoriteTrackingPage } from "./pages/my/FavoriteTrackingPage";
import { FavoriteProductsPage } from "./pages/my/FavoriteProductsPage";
import { WishlistPage } from "./pages/wishlist/WishlistPage";
import { WishlistCategoryPage } from "./pages/wishlist/WishlistCategoryPage";
import { WishlistSetPage } from "./pages/wishlist/WishlistSetPage";
import { PriceTrackingAddPage } from "./pages/priceTracking/PriceTrackingAddPage";
import { PriceHistoryPage } from "./pages/priceTracking/PriceHistoryPage";
import { CareRecommendationPage } from "./pages/recommendation/CareRecommendationPage";
import { MyProductRegisterPage } from "./pages/my/MyProductRegisterPage";
import { MyProductListPage } from "./pages/my/MyProductListPage";
import { KioskPage } from "./pages/kiosk/KioskPage";

export const router = createBrowserRouter([
  // 인증 불필요
  { path: "/", element: <LoginPage /> },
  { path: "/auth/social", element: <KakaoCallbackPage /> },
  { path: "/auth/google", element: <GoogleCallbackPage /> },
  { path: "/kiosk", element: <KioskPage /> },

  // 인증 필요
  {
    element: <AuthGuard />,
    children: [
      { path: "/onboarding/intro", element: <IntroPage /> },
      { path: "/onboarding/profile", element: <ProfileSetupPage /> },
      { path: "/onboarding/preference", element: <PreferenceSetupPage /> },
      { path: "/onboarding/products", element: <KnownProductSetupPage /> },
      { path: "/onboarding/photo", element: <PhotoRegisterPage /> },
      { path: "/onboarding/product-search", element: <ProductSearchSetupPage /> },
      { path: "/onboarding/search-empty", element: <SearchEmptyPage /> },
      { path: "/onboarding/complete", element: <OnboardingCompletePage /> },
      { path: "/home", element: <HomePage /> },
      { path: "/environment", element: <EnvironmentPage /> },
      { path: "/environment/recommend", element: <EnvironmentRecommendPage /> },
      { path: "/search", element: <SearchResultPage /> },
      { path: "/product/recognize", element: <ProductRecognizePage /> },
      { path: "/product/:productId", element: <ProductDetailPage /> },
      { path: "/product/:productId/compatibility", element: <CompatibilityPage /> },
      { path: "/routine-check", element: <RoutineCheckPage /> },
      { path: "/notifications", element: <NotificationPage /> },
      { path: "/my/products", element: <MyProductListPage /> },
      { path: "/my/products/new", element: <MyProductRegisterPage /> },
      { path: "/recommendation/care", element: <CareRecommendationPage /> },
      // 제품 조회는 검색 화면의 고르기 모드로 합쳤다. 예전 주소는 그리로 보낸다.
      { path: "/recommendation/lookup", element: <Navigate to="/search?pick=evaluate" replace /> },
      { path: "/recommendation/nfc-scan", element: <NfcScanPage /> },
      { path: "/recommendation/nfc-scan/demo", element: <NfcScanPage /> },
      { path: "/recommendation/extra-info", element: <ExtraInfoPage /> },
      { path: "/recommendation/loading", element: <RecommendationLoadingPage /> },
      { path: "/recommendation/result", element: <RecommendationResultPage /> },
      { path: "/my", element: <MyPage /> },
      { path: "/my/profile", element: <ProfileEditPage /> },
      { path: "/my/skin", element: <SkinInfoEditPage /> },
      { path: "/my/settings", element: <SettingsPage /> },
      { path: "/favorites", element: <FavoriteTrackingPage /> },
      { path: "/favorites/products", element: <FavoriteProductsPage /> },
      { path: "/wishlist", element: <WishlistPage /> },
      { path: "/wishlist/sets/:setId", element: <WishlistSetPage /> },
      { path: "/wishlist/:category", element: <WishlistCategoryPage /> },
      { path: "/price-tracking/add", element: <PriceTrackingAddPage /> },
      { path: "/price-tracking/:trackingId", element: <PriceHistoryPage /> },
    ],
  },
]);
