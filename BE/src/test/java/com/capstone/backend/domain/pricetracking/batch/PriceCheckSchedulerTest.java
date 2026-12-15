package com.capstone.backend.domain.pricetracking.batch;

import com.capstone.backend.common.config.HwadamProperties;
import com.capstone.backend.domain.notification.entity.Notification;
import com.capstone.backend.domain.notification.repository.NotificationRepository;
import com.capstone.backend.domain.pricetracking.entity.PriceTracking;
import com.capstone.backend.domain.pricetracking.repository.PriceTrackingRepository;
import com.capstone.backend.domain.pricetracking.service.PriceHistoryRecorder;
import com.capstone.backend.domain.product.entity.Product;
import com.capstone.backend.domain.user.entity.User;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.test.util.ReflectionTestUtils;

import java.time.LocalDateTime;
import java.util.List;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.BDDMockito.given;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;

class PriceCheckSchedulerTest {

    private final PriceTrackingRepository trackingRepository = mock(PriceTrackingRepository.class);
    private final PriceHistoryRecorder recorder = mock(PriceHistoryRecorder.class);
    private final NotificationRepository notificationRepository = mock(NotificationRepository.class);
    private final PriceCheckScheduler scheduler =
            new PriceCheckScheduler(trackingRepository, recorder, notificationRepository, new HwadamProperties());

    private static Product product(Integer lowestPrice) {
        Product product = Product.builder().name("수분 크림").brand("브랜드").lowestPrice(lowestPrice).build();
        ReflectionTestUtils.setField(product, "id", UUID.randomUUID());
        return product;
    }

    private static User user(boolean targetPriceAlert) {
        User user = User.builder().name("사용자").targetPriceAlert(targetPriceAlert).build();
        ReflectionTestUtils.setField(user, "id", UUID.randomUUID());
        return user;
    }

    private static PriceTracking tracking(Product product, User user, int targetPrice, boolean alertEnabled, boolean achieved) {
        LocalDateTime createdAt = LocalDateTime.now().minusDays(3);
        PriceTracking tracking = PriceTracking.builder()
                .user(user)
                .product(product)
                .targetPrice(targetPrice)
                .alertEnabled(alertEnabled)
                .isAchieved(achieved)
                .createdAt(createdAt)
                .updatedAt(createdAt)
                .build();
        ReflectionTestUtils.setField(tracking, "id", UUID.randomUUID());
        return tracking;
    }

    @Test
    void 최저가가_목표가_이하면_달성으로_바꾸고_알림을_만든다() {
        Product product = product(20000);
        PriceTracking tracking = tracking(product, user(true), 21000, true, false);
        given(trackingRepository.findAllWithProductAndUser()).willReturn(List.of(tracking));
        given(trackingRepository.markAchieved(eq(tracking.getId()), eq(20000), any())).willReturn(1);

        scheduler.check();

        verify(trackingRepository).markAchieved(eq(tracking.getId()), eq(20000), any());
        ArgumentCaptor<Notification> captor = ArgumentCaptor.forClass(Notification.class);
        verify(notificationRepository).save(captor.capture());
        Notification notification = captor.getValue();
        assertThat(notification.getUserId()).isEqualTo(tracking.getUser().getId());
        assertThat(notification.getType()).isEqualTo(PriceCheckScheduler.NOTIFICATION_TYPE);
        assertThat(notification.getBody()).contains("수분 크림", "20,000원", "21,000원");
        assertThat(notification.getMetadata()).containsEntry("trackingId", tracking.getId().toString());
    }

    @Test
    void 최저가가_목표가보다_높으면_그대로_둔다() {
        PriceTracking tracking = tracking(product(25000), user(true), 21000, true, false);
        given(trackingRepository.findAllWithProductAndUser()).willReturn(List.of(tracking));

        scheduler.check();

        verify(trackingRepository, never()).markAchieved(any(), anyInt(), any());
        verify(notificationRepository, never()).save(any());
    }

    @Test
    void 배치가_읽은_뒤_사용자가_목표가를_바꿔_달성으로_바뀌지_않으면_알리지_않는다() {
        PriceTracking tracking = tracking(product(20000), user(true), 21000, true, false);
        given(trackingRepository.findAllWithProductAndUser()).willReturn(List.of(tracking));
        given(trackingRepository.markAchieved(any(), anyInt(), any())).willReturn(0);

        scheduler.check();

        verify(notificationRepository, never()).save(any());
    }

    @Test
    void 추적_알림이나_사용자_목표가_알림이_꺼져_있으면_달성만_하고_알리지_않는다() {
        PriceTracking alertOff = tracking(product(20000), user(true), 21000, false, false);
        PriceTracking userAlertOff = tracking(product(20000), user(false), 21000, true, false);
        given(trackingRepository.findAllWithProductAndUser()).willReturn(List.of(alertOff, userAlertOff));
        given(trackingRepository.markAchieved(any(), anyInt(), any())).willReturn(1);

        scheduler.check();

        verify(trackingRepository, times(2)).markAchieved(any(), anyInt(), any());
        verify(notificationRepository, never()).save(any());
    }

    @Test
    void 이미_달성한_추적은_다시_알리지_않는다() {
        PriceTracking tracking = tracking(product(20000), user(true), 21000, true, true);
        given(trackingRepository.findAllWithProductAndUser()).willReturn(List.of(tracking));

        scheduler.check();

        verify(trackingRepository, never()).markAchieved(any(), anyInt(), any());
        verify(notificationRepository, never()).save(any());
    }

    @Test
    void 가격이_없으면_달성으로_보지_않는다() {
        PriceTracking tracking = tracking(product(null), user(true), 21000, true, false);
        given(trackingRepository.findAllWithProductAndUser()).willReturn(List.of(tracking));

        scheduler.check();

        verify(trackingRepository, never()).markAchieved(any(), anyInt(), any());
    }

    @Test
    void 같은_제품을_여러_명이_추적해도_가격은_한_번만_기록한다() {
        Product product = product(25000);
        PriceTracking first = tracking(product, user(true), 21000, true, false);
        PriceTracking second = tracking(product, user(true), 22000, true, true);
        given(trackingRepository.findAllWithProductAndUser()).willReturn(List.of(first, second));

        scheduler.check();

        verify(recorder, times(1)).recordToday(any(), any());
    }
}
