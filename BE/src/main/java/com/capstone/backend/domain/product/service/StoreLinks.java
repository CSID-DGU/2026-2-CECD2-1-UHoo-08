package com.capstone.backend.domain.product.service;

import com.capstone.backend.domain.product.entity.Product;

import java.net.URI;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.Locale;
import java.util.Map;

/**
 * 구매처를 눌렀을 때 갈 주소를 정한다.
 *
 * 저장된 구매 주소가 있으면 그 주소, 없으면 그 쇼핑몰에서 상품을 검색한 결과다. 모르는 쇼핑몰은 null 이다.
 */
public final class StoreLinks {

    private static final String OLIVE_YOUNG = "올리브영";

    /** 쇼핑몰 이름에 든 말과 검색 주소. 네이버쇼핑 (판매자 A) 처럼 뒤에 말이 붙기도 한다 */
    private static final Map<String, String> SEARCH_URLS = new LinkedHashMap<>();

    static {
        SEARCH_URLS.put(OLIVE_YOUNG, "https://www.oliveyoung.co.kr/store/search/getSearchMain.do?query=");
        SEARCH_URLS.put("쿠팡", "https://www.coupang.com/np/search?q=");
        SEARCH_URLS.put("네이버", "https://search.shopping.naver.com/search/all?query=");
        SEARCH_URLS.put("11번가", "https://search.11st.co.kr/Search.tmall?kwd=");
    }

    private StoreLinks() {
    }

    public static String resolve(String storeName, String purchaseUrl, Product product) {
        if (isWebUrl(purchaseUrl)) {
            return purchaseUrl;
        }
        if (storeName == null) {
            return null;
        }
        return SEARCH_URLS.entrySet().stream()
                .filter(entry -> storeName.contains(entry.getKey()))
                .map(entry -> entry.getValue()
                        + URLEncoder.encode(searchText(entry.getKey(), product), StandardCharsets.UTF_8))
                .findFirst()
                .orElse(null);
    }

    /**
     * 이름만으로는 다른 브랜드 상품이 나올 수 있어 브랜드를 붙인다. 이름에 이미 있으면 붙이지 않는다.
     *
     * 올리브영은 영문 브랜드를 붙이면 결과가 없는 상품이 있어 이름으로만 찾는다.
     */
    private static String searchText(String store, Product product) {
        String name = product.getName() == null ? "" : product.getName().strip();
        String brand = product.getBrand() == null ? "" : product.getBrand().strip();
        if (OLIVE_YOUNG.equals(store) || name.toLowerCase(Locale.ROOT).contains(brand.toLowerCase(Locale.ROOT))) {
            return name;
        }
        return (brand + " " + name).strip();
    }

    /** 화면이 그대로 링크로 쓰므로 웹 주소만 내보낸다 */
    private static boolean isWebUrl(String url) {
        if (url == null || url.isBlank()) {
            return false;
        }
        try {
            URI uri = URI.create(url.strip());
            return uri.getHost() != null
                    && ("https".equalsIgnoreCase(uri.getScheme()) || "http".equalsIgnoreCase(uri.getScheme()));
        } catch (IllegalArgumentException e) {
            return false;
        }
    }
}
