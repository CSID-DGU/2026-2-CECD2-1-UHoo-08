package com.capstone.backend.domain.pricetracking.service;

import com.capstone.backend.domain.product.entity.PriceHistory;
import com.capstone.backend.domain.product.entity.Product;
import com.capstone.backend.domain.product.repository.PriceHistoryRepository;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.test.util.ReflectionTestUtils;

import java.time.LocalDateTime;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.BDDMockito.given;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;

class PriceHistoryRecorderTest {

    private static final LocalDateTime NOW = LocalDateTime.of(2026, 12, 15, 7, 0);

    private final PriceHistoryRepository repository = mock(PriceHistoryRepository.class);
    private final PriceHistoryRecorder recorder = new PriceHistoryRecorder(repository);

    private static Product product(Integer lowestPrice) {
        Product product = Product.builder().name("수분 크림").brand("브랜드").lowestPrice(lowestPrice).build();
        ReflectionTestUtils.setField(product, "id", UUID.randomUUID());
        return product;
    }

    @Test
    void 오늘_기록이_없으면_현재_최저가를_남긴다() {
        Product product = product(25000);
        given(repository.existsByProductIdAndRecordedAtGreaterThanEqual(product.getId(), NOW.toLocalDate().atStartOfDay()))
                .willReturn(false);

        assertThat(recorder.recordToday(product, NOW)).isTrue();

        ArgumentCaptor<PriceHistory> captor = ArgumentCaptor.forClass(PriceHistory.class);
        verify(repository).save(captor.capture());
        assertThat(captor.getValue().getPrice()).isEqualTo(25000);
        assertThat(captor.getValue().getRecordedAt()).isEqualTo(NOW);
    }

    @Test
    void 오늘_이미_남겼으면_다시_남기지_않는다() {
        Product product = product(25000);
        given(repository.existsByProductIdAndRecordedAtGreaterThanEqual(product.getId(), NOW.toLocalDate().atStartOfDay()))
                .willReturn(true);

        assertThat(recorder.recordToday(product, NOW)).isFalse();
        verify(repository, never()).save(any());
    }

    @Test
    void 가격이_없으면_남기지_않는다() {
        assertThat(recorder.recordToday(product(null), NOW)).isFalse();
        verify(repository, never()).save(any());
    }
}
