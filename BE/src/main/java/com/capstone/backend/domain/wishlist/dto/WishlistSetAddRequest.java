package com.capstone.backend.domain.wishlist.dto;

import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;
import lombok.AllArgsConstructor;
import lombok.Getter;
import lombok.NoArgsConstructor;

import java.util.UUID;

/** 예산 세트 결과의 조합 하나를 세트로 찜한다 */
@Getter
@NoArgsConstructor
@AllArgsConstructor
public class WishlistSetAddRequest {
    /** 예산 세트 결과의 jobId */
    @NotNull
    private UUID jobId;
    /** 결과의 bundles[].index. 1부터 */
    @NotNull
    @Min(1)
    private Integer bundleIndex;
}
