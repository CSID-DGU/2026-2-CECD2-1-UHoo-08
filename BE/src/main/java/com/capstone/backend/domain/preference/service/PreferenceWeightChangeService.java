package com.capstone.backend.domain.preference.service;

import com.capstone.backend.common.exception.BusinessException;
import com.capstone.backend.common.exception.ErrorCode;
import com.capstone.backend.domain.preference.dto.response.PreferenceChangeRevertResponse;
import com.capstone.backend.domain.preference.entity.PreferenceWeightChange;
import com.capstone.backend.domain.preference.repository.PreferenceWeightChangeRepository;
import com.capstone.backend.domain.recommendation.service.RecommendationJobService;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.OffsetDateTime;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.UUID;

/**
 * 가중치를 움직인 변경을 사용자가 되돌린다.
 *
 * 화면의 안내는 가장 최근 변경의 문장 한 줄이다. 같은 이유의 피드백을 여러 번 남기면 같은 문장의 변경이 이어서 쌓이는데,
 * 한 건만 되돌리면 안내도 순위도 그대로여서 눌러도 바뀐 게 없어 보인다. 그래서 같은 문장으로 이어진 변경을 함께 되돌린다.
 *
 * BE 는 되돌린 시각만 남긴다. 가중치는 AI 가 되돌리지 않은 변경만 합쳐 다시 계산한다.
 */
@Service
@RequiredArgsConstructor
public class PreferenceWeightChangeService {

    private final PreferenceWeightChangeRepository changeRepository;
    private final RecommendationJobService recommendationJobService;

    /**
     * 내 변경이 아니면 NOT_FOUND, 이미 되돌렸으면 CHANGE_NOT_REVERTIBLE. 커밋되면 AI 에 가중치를 다시 계산하라고 알린다.
     * 되돌린 시각은 조건부로 남겨, 같은 변경을 동시에 되돌려도 한 요청만 성공한다.
     * 같은 문장으로 이어진 변경도 함께 되돌린다.
     */
    @Transactional
    public PreferenceChangeRevertResponse revert(UUID userId, UUID changeId) {
        return revert(userId, changeId, OffsetDateTime.now());
    }

    PreferenceChangeRevertResponse revert(UUID userId, UUID changeId, OffsetDateTime now) {
        changeRepository.findByIdAndUserId(changeId, userId)
                .orElseThrow(() -> new BusinessException(ErrorCode.NOT_FOUND));
        List<UUID> together = sameNotice(
                changeRepository.findByUserIdAndRevertedAtIsNullOrderByCreatedAtDesc(userId), changeId);
        if (changeRepository.markReverted(changeId, now) == 0) {
            throw new BusinessException(ErrorCode.CHANGE_NOT_REVERTIBLE);
        }
        int count = 1 + (together.isEmpty() ? 0 : changeRepository.markRevertedAll(together, now));

        recommendationJobService.requestFeedbackApply(userId);
        return new PreferenceChangeRevertResponse(changeId, true, count);
    }

    /**
     * 이 변경과 같은 문장으로 앞뒤에 이어진 변경의 id. 이 변경은 뺀다.
     * 사이에 다른 문장의 변경이 끼면 거기서 끊는다. 그 너머는 다른 안내에 묶인 변경이다.
     *
     * @param active 되돌리지 않은 변경. 최근 것부터
     */
    static List<UUID> sameNotice(List<PreferenceWeightChange> active, UUID changeId) {
        int at = -1;
        for (int i = 0; i < active.size(); i++) {
            if (active.get(i).getId().equals(changeId)) {
                at = i;
                break;
            }
        }
        if (at < 0) {
            return List.of();
        }
        String text = active.get(at).getText();
        List<UUID> ids = new ArrayList<>();
        for (int i = at - 1; i >= 0 && Objects.equals(active.get(i).getText(), text); i--) {
            ids.add(active.get(i).getId());
        }
        for (int i = at + 1; i < active.size() && Objects.equals(active.get(i).getText(), text); i++) {
            ids.add(active.get(i).getId());
        }
        return ids;
    }
}
