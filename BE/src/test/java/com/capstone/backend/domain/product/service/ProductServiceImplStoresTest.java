package com.capstone.backend.domain.product.service;

import com.capstone.backend.domain.product.dto.response.ProductDetailResponse;
import com.capstone.backend.domain.product.entity.Product;
import com.capstone.backend.domain.product.repository.ProductRepository;
import com.capstone.backend.domain.product.repository.ProductViewRepository;
import com.capstone.backend.domain.wishlist.repository.WishlistRepository;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import java.util.List;
import java.util.Optional;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.BDDMockito.given;

@ExtendWith(MockitoExtension.class)
class ProductServiceImplStoresTest {

    @Mock
    ProductRepository productRepository;
    @Mock
    ProductViewRepository productViewRepository;
    @Mock
    WishlistRepository wishlistRepository;

    @Test
    void 상품_상세의_구매처마다_구매_링크를_준다() {
        ObjectMapper mapper = new ObjectMapper().disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
        ProductServiceImpl service =
                new ProductServiceImpl(productRepository, productViewRepository, wishlistRepository, mapper);
        UUID userId = UUID.randomUUID();
        UUID productId = UUID.randomUUID();
        Product product = Product.builder().id(productId).name("아넷사 젤").brand("ANESSA").category("sun")
                .stores("""
                        [{"storeName":"올리브영","price":100,"isLowest":true,"shippingInfo":"무료배송","purchaseUrl":"https://a.com/1"},
                         {"storeName":"쿠팡","price":200,"isLowest":false,"shippingInfo":"무료배송"}]""")
                .build();
        given(productRepository.findById(productId)).willReturn(Optional.of(product));
        given(wishlistRepository.findByUserIdAndProductId(userId, productId)).willReturn(Optional.empty());

        List<ProductDetailResponse.StoreInfo> stores = service.getProductDetail(userId, productId).getStores();

        assertThat(stores.get(0).getPurchaseUrl()).isEqualTo("https://a.com/1");
        assertThat(stores.get(0).getIsLowest()).isTrue();
        assertThat(stores.get(1).getPurchaseUrl()).startsWith("https://www.coupang.com/np/search?q=");
        assertThat(stores.get(1).getPrice()).isEqualTo(200);
    }
}
