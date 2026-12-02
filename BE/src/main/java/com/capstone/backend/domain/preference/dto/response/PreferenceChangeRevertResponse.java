package com.capstone.backend.domain.preference.dto.response;

import lombok.AllArgsConstructor;
import lombok.Getter;

import java.util.UUID;

/** 가중치 변경 되돌리기 결과 */
@Getter
@AllArgsConstructor
public class PreferenceChangeRevertResponse {
    private UUID changeId;
    private boolean reverted;
    /** 함께 되돌린 변경 수. 같은 안내로 이어진 변경을 한 번에 되돌린다 */
    private int revertedCount;
}
