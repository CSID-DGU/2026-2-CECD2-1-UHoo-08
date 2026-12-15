package com.capstone.backend.domain.pricetracking.service;

import com.capstone.backend.domain.product.entity.PriceHistory;
import com.capstone.backend.domain.product.entity.Product;
import com.capstone.backend.domain.product.repository.PriceHistoryRepository;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Component;

import java.time.LocalDateTime;

/**
 * 제품의 현재 최저가를 가격 기록(price_histories)에 남긴다.
 *
 * 가격은 상품 수집기가 다시 돌 때만 바뀌므로 하루에 한 번만 남긴다. 같은 날 다시 불려도 새로 쌓지 않는다.
 * now 는 서비스 시간대(한국) 기준이다. 차트가 기록한 날짜로 묶기 때문이다.
 */
@Component
@RequiredArgsConstructor
public class PriceHistoryRecorder {

    private final PriceHistoryRepository priceHistoryRepository;

    /** @return 새로 남겼으면 true. 가격이 없거나 오늘 이미 남겼으면 false */
    public boolean recordToday(Product product, LocalDateTime now) {
        Integer price = product.getLowestPrice();
        if (price == null) {
            return false;
        }
        LocalDateTime todayStart = now.toLocalDate().atStartOfDay();
        if (priceHistoryRepository.existsByProductIdAndRecordedAtGreaterThanEqual(product.getId(), todayStart)) {
            return false;
        }
        priceHistoryRepository.save(PriceHistory.builder()
                .product(product)
                .price(price)
                .recordedAt(now)
                .build());
        return true;
    }
}
