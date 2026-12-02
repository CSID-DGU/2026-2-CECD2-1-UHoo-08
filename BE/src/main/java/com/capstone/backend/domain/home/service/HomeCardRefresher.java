package com.capstone.backend.domain.home.service;

import com.capstone.backend.common.ai.AiInternalClient;
import com.capstone.backend.common.ai.dto.AiInternalDtos.HomeRunRequest;
import com.capstone.backend.domain.home.enums.HomeRecommendationKind;
import com.capstone.backend.domain.user.repository.UserRepository;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Component;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;

import java.util.UUID;

/**
 * 보유 제품이나 지역이 바뀌면 하루 배치를 기다리지 않고 환경 카드를 다시 만들도록 AI 에 요청한다.
 *
 * AI 가 바뀐 값을 읽도록 커밋된 뒤에 요청한다. 요청이 실패해도 보유 제품, 지역 변경은 그대로 성공하고,
 * 카드는 다음 배치에서 갱신된다.
 */
@Slf4j
@Component
@RequiredArgsConstructor
public class HomeCardRefresher {

    private final UserRepository userRepository;
    private final AiInternalClient aiInternalClient;

    /** 지역을 설정하지 않은 사용자는 환경 카드가 없으므로 요청하지 않는다 */
    public void refreshEnv(UUID userId) {
        boolean hasRegion = userRepository.findById(userId)
                .filter(user -> user.getRegion() != null && !user.getRegion().isBlank())
                .isPresent();
        if (!hasRegion) {
            return;
        }
        if (!TransactionSynchronizationManager.isSynchronizationActive()) {
            request(userId);
            return;
        }
        TransactionSynchronizationManager.registerSynchronization(new TransactionSynchronization() {
            @Override
            public void afterCommit() {
                request(userId);
            }
        });
    }

    private void request(UUID userId) {
        try {
            aiInternalClient.runHome(new HomeRunRequest(userId.toString(), HomeRecommendationKind.ENV.name()));
        } catch (RuntimeException e) {
            log.warn("[HomeCard] 환경 카드 갱신 요청 실패: userId={}, error={}", userId, e.getMessage());
        }
    }
}
