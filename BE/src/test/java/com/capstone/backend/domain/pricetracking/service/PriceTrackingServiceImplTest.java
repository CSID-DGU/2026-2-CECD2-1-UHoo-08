package com.capstone.backend.domain.pricetracking.service;

import com.capstone.backend.common.config.HwadamProperties;
import com.capstone.backend.common.exception.BusinessException;
import com.capstone.backend.common.exception.ErrorCode;
import com.capstone.backend.domain.pricetracking.dto.request.PriceTrackingCreateRequest;
import com.capstone.backend.domain.pricetracking.dto.request.PriceTrackingUpdateRequest;
import com.capstone.backend.domain.pricetracking.entity.PriceTracking;
import com.capstone.backend.domain.pricetracking.repository.PriceTrackingRepository;
import com.capstone.backend.domain.product.entity.Product;
import com.capstone.backend.domain.product.repository.PriceHistoryRepository;
import com.capstone.backend.domain.product.repository.ProductRepository;
import com.capstone.backend.domain.user.entity.User;
import com.capstone.backend.domain.user.repository.UserRepository;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.test.util.ReflectionTestUtils;

import java.util.Optional;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.BDDMockito.given;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

class PriceTrackingServiceImplTest {

    private final PriceTrackingRepository trackingRepository = mock(PriceTrackingRepository.class);
    private final ProductRepository productRepository = mock(ProductRepository.class);
    private final UserRepository userRepository = mock(UserRepository.class);
    private final PriceTrackingServiceImpl service = new PriceTrackingServiceImpl(
            trackingRepository, productRepository, mock(PriceHistoryRepository.class), userRepository,
            new ObjectMapper(), mock(PriceHistoryRecorder.class), new HwadamProperties());

    private static Product product(int lowestPrice) {
        Product product = Product.builder().name("수분 크림").brand("브랜드").lowestPrice(lowestPrice).build();
        ReflectionTestUtils.setField(product, "id", UUID.randomUUID());
        return product;
    }

    @Test
    void 추적을_시작할_때_목표가가_현재_최저가_이상이면_목표가_오류를_준다() {
        Product product = product(20000);
        UUID userId = UUID.randomUUID();
        PriceTrackingCreateRequest request = new PriceTrackingCreateRequest();
        ReflectionTestUtils.setField(request, "productId", product.getId());
        ReflectionTestUtils.setField(request, "targetPrice", 20000);
        ReflectionTestUtils.setField(request, "alertEnabled", true);
        given(productRepository.findById(product.getId())).willReturn(Optional.of(product));

        assertThatThrownBy(() -> service.startTracking(userId, request))
                .isInstanceOfSatisfying(BusinessException.class,
                        e -> assertThat(e.getErrorCode()).isEqualTo(ErrorCode.TARGET_PRICE_TOO_HIGH));
    }

    @Test
    void 목표가를_고칠_때_현재_최저가_이상이면_목표가_오류를_준다() {
        UUID userId = UUID.randomUUID();
        UUID trackingId = UUID.randomUUID();
        PriceTracking tracking = PriceTracking.builder().product(product(20000)).targetPrice(18000).build();
        PriceTrackingUpdateRequest request = new PriceTrackingUpdateRequest();
        ReflectionTestUtils.setField(request, "targetPrice", 21000);
        given(trackingRepository.findByIdAndUserId(trackingId, userId)).willReturn(Optional.of(tracking));

        assertThatThrownBy(() -> service.updateTracking(userId, trackingId, request))
                .isInstanceOfSatisfying(BusinessException.class,
                        e -> assertThat(e.getErrorCode()).isEqualTo(ErrorCode.TARGET_PRICE_TOO_HIGH));
    }

    @Test
    void 추적을_시작할_때의_현재_최저가를_시작_가격으로_남긴다() {
        Product product = product(20000);
        UUID userId = UUID.randomUUID();
        User user = User.builder().name("사용자").build();
        ReflectionTestUtils.setField(user, "id", userId);
        PriceTrackingCreateRequest request = new PriceTrackingCreateRequest();
        ReflectionTestUtils.setField(request, "productId", product.getId());
        ReflectionTestUtils.setField(request, "targetPrice", 18000);
        ReflectionTestUtils.setField(request, "alertEnabled", true);
        given(productRepository.findById(product.getId())).willReturn(Optional.of(product));
        given(userRepository.findById(userId)).willReturn(Optional.of(user));
        given(trackingRepository.save(any(PriceTracking.class))).willAnswer(invocation -> invocation.getArgument(0));

        service.startTracking(userId, request);

        ArgumentCaptor<PriceTracking> captor = ArgumentCaptor.forClass(PriceTracking.class);
        verify(trackingRepository).save(captor.capture());
        assertThat(captor.getValue().getStartPrice()).isEqualTo(20000);
    }
}
