package com.capstone.backend.domain.home.service;

import com.capstone.backend.common.ai.AiInternalClient;
import com.capstone.backend.common.ai.dto.AiInternalDtos.HomeRunRequest;
import com.capstone.backend.domain.product.enums.UsageType;
import com.capstone.backend.domain.product.repository.UserProductRepository;
import com.capstone.backend.domain.user.entity.User;
import com.capstone.backend.domain.user.repository.UserRepository;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;

import java.util.Optional;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThatCode;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.BDDMockito.given;
import static org.mockito.BDDMockito.willThrow;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

class HomeCardRefresherTest {

    private final UserRepository userRepository = mock(UserRepository.class);
    private final AiInternalClient aiInternalClient = mock(AiInternalClient.class);
    private final UserProductRepository userProductRepository = mock(UserProductRepository.class);
    private final HomeCardRefresher refresher =
            new HomeCardRefresher(userRepository, userProductRepository, aiInternalClient);
    private final UUID userId = UUID.randomUUID();

    private void givenRegion(String region) {
        User user = mock(User.class);
        given(user.getRegion()).willReturn(region);
        given(userRepository.findById(userId)).willReturn(Optional.of(user));
    }

    private void givenUsing(long count) {
        given(userProductRepository.countByUserIdAndUsageType(userId, UsageType.USING)).willReturn(count);
    }

    @AfterEach
    void 트랜잭션_동기화를_정리한다() {
        if (TransactionSynchronizationManager.isSynchronizationActive()) {
            TransactionSynchronizationManager.clearSynchronization();
        }
    }

    @Test
    void 커밋된_뒤에_환경_카드를_요청한다() {
        givenRegion("서울");
        TransactionSynchronizationManager.initSynchronization();

        refresher.refreshEnv(userId);

        verifyNoInteractions(aiInternalClient);
        TransactionSynchronizationManager.getSynchronizations().forEach(TransactionSynchronization::afterCommit);
        verify(aiInternalClient).runHome(new HomeRunRequest(userId.toString(), "ENV"));
    }

    @Test
    void 지역이_비어_있으면_요청하지_않는다() {
        givenRegion(" ");

        refresher.refreshEnv(userId);

        verifyNoInteractions(aiInternalClient);
    }

    @Test
    void 요청에_실패해도_예외를_올리지_않는다() {
        givenRegion("서울");
        willThrow(new IllegalStateException("연결 실패")).given(aiInternalClient).runHome(any());

        assertThatCode(() -> refresher.refreshEnv(userId)).doesNotThrowAnyException();
    }

    @Test
    void 커밋된_뒤에_루틴_점검을_요청한다() {
        givenUsing(2);
        TransactionSynchronizationManager.initSynchronization();

        refresher.refreshRoutine(userId);

        verifyNoInteractions(aiInternalClient);
        TransactionSynchronizationManager.getSynchronizations().forEach(TransactionSynchronization::afterCommit);
        verify(aiInternalClient).runHome(new HomeRunRequest(userId.toString(), "ROUTINE"));
    }

    @Test
    void 쓰는_중인_제품이_둘보다_적으면_루틴_점검을_요청하지_않는다() {
        givenUsing(1);

        refresher.refreshRoutine(userId);

        verifyNoInteractions(aiInternalClient);
    }

    @Test
    void 루틴_점검_요청에_실패해도_예외를_올리지_않는다() {
        givenUsing(3);
        willThrow(new IllegalStateException("연결 실패")).given(aiInternalClient).runHome(any());

        assertThatCode(() -> refresher.refreshRoutine(userId)).doesNotThrowAnyException();
    }
}
