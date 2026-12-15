package com.capstone.backend.domain.pricetracking.batch;

import com.capstone.backend.common.config.HwadamProperties;
import com.capstone.backend.domain.notification.entity.Notification;
import com.capstone.backend.domain.notification.repository.NotificationRepository;
import com.capstone.backend.domain.pricetracking.entity.PriceTracking;
import com.capstone.backend.domain.pricetracking.repository.PriceTrackingRepository;
import com.capstone.backend.domain.pricetracking.service.PriceHistoryRecorder;
import com.capstone.backend.domain.product.entity.Product;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

import java.time.LocalDateTime;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

/**
 * 하루 한 번 추적 중인 제품의 가격을 기록하고 목표가 도달을 확인한다.
 *
 * 가격 기록은 달성한 추적의 제품도 남긴다. 가격 추이 화면은 달성 뒤에도 볼 수 있기 때문이다.
 * 현재 최저가가 목표가 이하가 되면 달성으로 바꾸고, 추적 알림과 사용자의 목표가 알림이 둘 다 켜져 있을 때만 알림을 만든다.
 * 이미 달성한 추적은 다시 알리지 않는다.
 * 달성은 조건을 건 UPDATE 로 바꾼다. 배치가 읽은 뒤 사용자가 목표가를 낮췄으면 달성으로 바꾸지 않는다.
 */
@Slf4j
@Component
@RequiredArgsConstructor
public class PriceCheckScheduler {

    static final String NOTIFICATION_TYPE = "PRICE_ALERT";

    private final PriceTrackingRepository priceTrackingRepository;
    private final PriceHistoryRecorder priceHistoryRecorder;
    private final NotificationRepository notificationRepository;
    private final HwadamProperties hwadamProperties;

    @Scheduled(cron = "${hwadam.batch.price-check-cron}", zone = "${hwadam.batch.zone}")
    @Transactional
    public void check() {
        LocalDateTime now = LocalDateTime.now(hwadamProperties.getZone());
        List<PriceTracking> trackings = priceTrackingRepository.findAllWithProductAndUser();

        Set<UUID> seenProducts = new HashSet<>();
        int recorded = 0;
        int achieved = 0;
        int notified = 0;

        for (PriceTracking tracking : trackings) {
            Product product = tracking.getProduct();
            if (seenProducts.add(product.getId()) && priceHistoryRecorder.recordToday(product, now)) {
                recorded++;
            }

            if (tracking.isAchieved() || !reachedTarget(tracking)) {
                continue;
            }
            // 엔티티를 고쳐 저장하면 모든 열이 다시 쓰여, 배치가 읽은 뒤 사용자가 바꾼 알림 설정을 덮어쓴다
            if (priceTrackingRepository.markAchieved(tracking.getId(), product.getLowestPrice(), now) == 0) {
                continue;
            }
            achieved++;

            if (tracking.isAlertEnabled() && tracking.getUser().isTargetPriceAlert()) {
                notificationRepository.save(notification(tracking, now));
                notified++;
            }
        }

        log.info("[PriceCheck] 추적 {}건, 가격 기록 {}건, 목표가 달성 {}건, 알림 {}건",
                trackings.size(), recorded, achieved, notified);
    }

    private static boolean reachedTarget(PriceTracking tracking) {
        Integer price = tracking.getProduct().getLowestPrice();
        return price != null && price <= tracking.getTargetPrice();
    }

    private static Notification notification(PriceTracking tracking, LocalDateTime now) {
        Product product = tracking.getProduct();
        return Notification.builder()
                .userId(tracking.getUser().getId())
                .type(NOTIFICATION_TYPE)
                .title("목표가에 도달했어요")
                // 서버 기본 로케일에 따라 천 단위 구분자가 바뀌지 않게 한국 형식으로 고정한다
                .body(String.format(Locale.KOREA, "%s이(가) %,d원이 됐어요. 목표가는 %,d원이에요.",
                        product.getName(), product.getLowestPrice(), tracking.getTargetPrice()))
                .isRead(false)
                .metadata(Map.of(
                        "trackingId", tracking.getId().toString(),
                        "productId", product.getId().toString()))
                .createdAt(now)
                .build();
    }
}
