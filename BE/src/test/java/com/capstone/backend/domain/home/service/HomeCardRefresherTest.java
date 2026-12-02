package com.capstone.backend.domain.home.service;

import com.capstone.backend.common.ai.AiInternalClient;
import com.capstone.backend.common.ai.dto.AiInternalDtos.HomeRunRequest;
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
    private final HomeCardRefresher refresher = new HomeCardRefresher(userRepository, aiInternalClient);
    private final UUID userId = UUID.randomUUID();

    private void givenRegion(String region) {
        User user = mock(User.class);
        given(user.getRegion()).willReturn(region);
        given(userRepository.findById(userId)).willReturn(Optional.of(user));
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
}
