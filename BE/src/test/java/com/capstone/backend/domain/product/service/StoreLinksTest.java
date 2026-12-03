package com.capstone.backend.domain.product.service;

import com.capstone.backend.domain.product.entity.Product;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.junit.jupiter.params.provider.NullSource;
import org.junit.jupiter.params.provider.ValueSource;

import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;

import static org.assertj.core.api.Assertions.assertThat;

class StoreLinksTest {

    private static final String URL =
            "https://www.oliveyoung.co.kr/store/goods/getGoodsDetail.do?goodsNo=A000000250429";

    private Product product(String brand, String name) {
        return Product.builder().brand(brand).name(name).category("sun").build();
    }

    @Test
    void 저장된_구매_주소를_그대로_쓴다() {
        assertThat(StoreLinks.resolve("올리브영", URL, product("ANESSA", "젤"))).isEqualTo(URL);
    }

    @ParameterizedTest
    @CsvSource({
            "쿠팡, https://www.coupang.com/np/search?q=",
            "네이버쇼핑, https://search.shopping.naver.com/search/all?query=",
            "네이버쇼핑 (판매자 A), https://search.shopping.naver.com/search/all?query=",
            "11번가, https://search.11st.co.kr/Search.tmall?kwd=",
    })
    void 구매_주소가_없으면_그_쇼핑몰의_검색_결과로_간다(String storeName, String prefix) {
        String url = StoreLinks.resolve(storeName, null, product("DR.G", "수딩 크림 B5+ & 세럼"));

        assertThat(url).startsWith(prefix);
        String query = url.substring(prefix.length());
        assertThat(query).doesNotContain("&", " ");
        assertThat(URLDecoder.decode(query, StandardCharsets.UTF_8)).isEqualTo("DR.G 수딩 크림 B5+ & 세럼");
    }

    @Test
    void 올리브영은_이름으로만_찾는다() {
        String url = StoreLinks.resolve("올리브영", null, product("MISE EN SCENE", "미쟝센 퍼펙트 세럼"));

        assertThat(url).startsWith("https://www.oliveyoung.co.kr/store/search/getSearchMain.do?query=");
        assertThat(URLDecoder.decode(url, StandardCharsets.UTF_8)).endsWith("query=미쟝센 퍼펙트 세럼");
    }

    @Test
    void 이름에_브랜드가_있으면_다시_붙이지_않는다() {
        String url = StoreLinks.resolve("쿠팡", null, product("CNP", "cnp 앰플"));

        assertThat(URLDecoder.decode(url, StandardCharsets.UTF_8)).endsWith("q=cnp 앰플");
    }

    @ParameterizedTest
    @NullSource
    @ValueSource(strings = {"", " ", "javascript:alert(1)", "/store/goods", "https://", "https://a b"})
    void 웹_주소가_아니면_쓰지_않는다(String purchaseUrl) {
        assertThat(StoreLinks.resolve("쿠팡", purchaseUrl, product("CNP", "앰플")))
                .startsWith("https://www.coupang.com/");
        assertThat(StoreLinks.resolve("모르는 곳", purchaseUrl, product("CNP", "앰플"))).isNull();
    }

    @Test
    void 쇼핑몰_이름이_없으면_비운다() {
        assertThat(StoreLinks.resolve(null, null, product("CNP", "앰플"))).isNull();
    }
}
