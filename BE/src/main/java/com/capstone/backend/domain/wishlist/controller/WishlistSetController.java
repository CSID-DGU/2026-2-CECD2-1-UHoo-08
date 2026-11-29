package com.capstone.backend.domain.wishlist.controller;

import com.capstone.backend.common.response.ApiResponse;
import com.capstone.backend.domain.wishlist.dto.WishlistSetAddRequest;
import com.capstone.backend.domain.wishlist.dto.WishlistSetListResponse;
import com.capstone.backend.domain.wishlist.dto.WishlistSetResponse;
import com.capstone.backend.domain.wishlist.service.WishlistSetService;
import com.capstone.backend.domain.wishlist.service.WishlistSetService.AddResult;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.*;

import java.util.UUID;

@RestController
@RequestMapping("/wishlists/sets")
@RequiredArgsConstructor
@Tag(name = "6. Wishlist", description = "찜 API")
public class WishlistSetController {

    private final WishlistSetService wishlistSetService;

    @Operation(summary = "예산 세트 조합을 세트로 찜",
            description = "예산 세트 결과의 jobId 와 조합 번호(bundles[].index)로 그 조합을 세트로 찜한다. " +
                    "찜한 때의 이름, 설명, 합계와 구성 제품을 남기고, 일반 찜 목록에는 넣지 않는다. " +
                    "새로 찜하면 201, 같은 조합을 이미 찜했으면 있던 세트를 200 으로 돌려준다. " +
                    "결과나 조합이 없으면 404 NOT_FOUND.")
    @PostMapping
    public ResponseEntity<ApiResponse<WishlistSetResponse>> add(
            @AuthenticationPrincipal UUID userId,
            @Valid @RequestBody WishlistSetAddRequest request) {
        AddResult result = wishlistSetService.add(userId, request);
        return ResponseEntity.status(result.created() ? HttpStatus.CREATED : HttpStatus.OK)
                .body(ApiResponse.success(result.set()));
    }

    @Operation(summary = "찜한 세트 목록", description = "최근에 찜한 순. 세트마다 구성 제품이 칸 순서대로 들어 있다.")
    @GetMapping
    public ResponseEntity<ApiResponse<WishlistSetListResponse>> list(@AuthenticationPrincipal UUID userId) {
        return ResponseEntity.ok(ApiResponse.success(wishlistSetService.list(userId)));
    }

    @Operation(summary = "찜한 세트 상세", description = "없거나 내 것이 아니면 404 NOT_FOUND.")
    @GetMapping("/{setId}")
    public ResponseEntity<ApiResponse<WishlistSetResponse>> get(
            @AuthenticationPrincipal UUID userId,
            @PathVariable UUID setId) {
        return ResponseEntity.ok(ApiResponse.success(wishlistSetService.get(userId, setId)));
    }

    @Operation(summary = "세트 찜 해제", description = "구성 제품까지 함께 지운다. 없거나 내 것이 아니면 404 NOT_FOUND.")
    @DeleteMapping("/{setId}")
    public ResponseEntity<ApiResponse<Void>> remove(
            @AuthenticationPrincipal UUID userId,
            @PathVariable UUID setId) {
        wishlistSetService.remove(userId, setId);
        return ResponseEntity.ok(ApiResponse.success(null));
    }
}
