package com.capstone.backend.domain.home.service;

import com.capstone.backend.common.ai.AiInternalClient;
import com.capstone.backend.common.ai.dto.AiInternalDtos.HomeRunRequest;
import com.capstone.backend.domain.home.enums.HomeRecommendationKind;
import com.capstone.backend.domain.product.enums.UsageType;
import com.capstone.backend.domain.product.repository.UserProductRepository;
import com.capstone.backend.domain.user.repository.UserRepository;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Component;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;

import java.util.UUID;

/**
 * 보유 제품이나 지역이 바뀌면 하루 배치를 기다리지 않고 홈 카드를 다시 만들도록 AI 에 요청한다.
 * 보유 제품이 바뀌면 루틴 점검과 환경 카드를, 지역이 바뀌면 환경 카드를 다시 만든다.
 *
 * AI 가 바뀐 값을 읽도록 커밋된 뒤에 요청한다. 요청이 실패해도 보유 제품, 지역 변경은 그대로 성공하고,
 * 카드는 다음 배치에서 갱신된다.
 */
@Slf4j
@Component
@RequiredArgsConstructor
public class HomeCardRefresher {

    private final UserRepository userRepository;
    private final UserProductRepository userProductRepository;
    private final AiInternalClient aiInternalClient;

    /** 지역을 설정하지 않은 사용자는 환경 카드가 없으므로 요청하지 않는다 */
    public void refreshEnv(UUID userId) {
        boolean hasRegion = userRepository.findById(userId)
                .filter(user -> user.getRegion() != null && !user.getRegion().isBlank())
                .isPresent();
        if (!hasRegion) {
            return;
        }
        afterCommit(userId, HomeRecommendationKind.ENV);
    }

    /**
     * 쓰는 중인 제품이 바뀐 뒤에 부른다. 지난 점검은 지금 제품과 달라 화면에 분석 전으로 나가므로 바로 다시 만든다.
     * 쓰는 중인 제품이 2개 미만이면 비교할 쌍이 없어 요청하지 않는다.
     */
    public void refreshRoutine(UUID userId) {
        if (userProductRepository.countByUserIdAndUsageType(userId, UsageType.USING)
                < RoutineCheckBuilder.MIN_PAIR_PRODUCTS) {
            return;
        }
        afterCommit(userId, HomeRecommendationKind.ROUTINE);
    }

    private void afterCommit(UUID userId, HomeRecommendationKind kind) {
        if (!TransactionSynchronizationManager.isSynchronizationActive()) {
            request(userId, kind);
            return;
        }
        TransactionSynchronizationManager.registerSynchronization(new TransactionSynchronization() {
            @Override
            public void afterCommit() {
                request(userId, kind);
            }
        });
    }

    private void request(UUID userId, HomeRecommendationKind kind) {
        try {
            aiInternalClient.runHome(new HomeRunRequest(userId.toString(), kind.name()));
        } catch (RuntimeException e) {
            log.warn("[HomeCard] 카드 갱신 요청 실패: userId={}, kind={}, error={}", userId, kind, e.getMessage());
        }
    }
}
