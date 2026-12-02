package com.capstone.backend.domain.recommendation.controller;

import com.capstone.backend.common.response.ApiResponse;
import com.capstone.backend.domain.recommendation.dto.request.BundleSwapRequest;
import com.capstone.backend.domain.recommendation.dto.request.ClarificationRequest;
import com.capstone.backend.domain.recommendation.dto.request.FeedbackRequest;
import com.capstone.backend.domain.recommendation.dto.request.ProductSearchRequest;
import com.capstone.backend.domain.recommendation.dto.request.RecommendationQueryRequest;
import com.capstone.backend.domain.recommendation.dto.request.RefinementRequest;
import com.capstone.backend.domain.recommendation.dto.request.RecommendationRequest;
import com.capstone.backend.domain.recommendation.dto.response.BundleSlotOptionsResponse;
import com.capstone.backend.domain.recommendation.dto.response.BundleSwapResponse;
import com.capstone.backend.domain.recommendation.dto.response.ClarificationResponse;
import com.capstone.backend.domain.recommendation.dto.response.FeedbackResponse;
import com.capstone.backend.domain.recommendation.dto.response.ProductSearchResponse;
import com.capstone.backend.domain.recommendation.dto.response.RecommendationJobResponse;
import com.capstone.backend.domain.recommendation.dto.response.RecommendationQueryResponse;
import com.capstone.backend.domain.recommendation.dto.response.RecommendationResultBody;
import com.capstone.backend.domain.recommendation.dto.response.RecommendationStatusResponse;
import com.capstone.backend.domain.recommendation.dto.response.RefinementHistoryResponse;
import com.capstone.backend.domain.recommendation.dto.response.RefinementOptionsResponse;
import com.capstone.backend.domain.recommendation.dto.response.RefinementResponse;
import com.capstone.backend.domain.recommendation.service.BundleOptionService;
import com.capstone.backend.domain.recommendation.service.RecommendationFeedbackService;
import com.capstone.backend.domain.recommendation.service.RecommendationJobService;
import com.capstone.backend.domain.recommendation.service.RecommendationRefineService;
import com.capstone.backend.domain.recommendation.service.RecommendationService;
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
@RequestMapping("/recommendations")
@RequiredArgsConstructor
@Tag(name = "8. Recommendation", description = "제품 추천 API")
public class RecommendationController {

    private final RecommendationService recommendationService;
    private final RecommendationJobService recommendationJobService;
    private final RecommendationRefineService recommendationRefineService;
    private final RecommendationFeedbackService recommendationFeedbackService;
    private final BundleOptionService bundleOptionService;

    @Operation(
            summary = "자연어 추천 요청",
            description = "검색창 문장이나 기준 상품으로 추천 job 을 만들고 202 로 jobId 를 바로 돌려준다. 진행은 statusUrl 로 폴링한다. " +
                    "query 와 baseProductId 중 하나는 있어야 한다. baseProductId 가 있으면 문장을 해석하지 않고 그 상품을 평가한다. " +
                    "없는 상품이면 404 PRODUCT_NOT_FOUND. " +
                    "basis: SELF(기본, 내 피부), POPULAR(전체 인기), OTHER(다른 사람, targetProfile 함께). " +
                    "SELF 인데 피부 정보가 없으면 404 SKIN_PROFILE_NOT_FOUND. " +
                    "POST /recommendations/search(동기)를 대체한다."
    )
    @PostMapping("/queries")
    public ResponseEntity<ApiResponse<RecommendationQueryResponse>> requestQuery(
            @AuthenticationPrincipal UUID userId,
            @Valid @RequestBody RecommendationQueryRequest request) {
        return ResponseEntity.status(HttpStatus.ACCEPTED)
                .body(ApiResponse.success(recommendationJobService.requestQuery(userId, request)));
    }

    /** 검색은 POST /recommendations/queries 로 옮겨 간다. FE 호출을 옮기면 지운다 */
    @Deprecated
    @Operation(summary = "자연어 제품 검색 (사용 중단)",
            description = "검색창 자연어 입력으로 벡터 검색 결과를 바로 돌려준다(동기). " +
                    "사용 중단. POST /recommendations/queries(비동기)로 대체한다. 요청, 상태 조회, 결과 조회 순서로 부르고, " +
                    "상태가 NEEDS_CLARIFICATION 이면 POST /recommendations/{jobId}/clarifications 로 답한 뒤 다시 상태를 조회한다.",
            deprecated = true)
    @PostMapping("/search")
    public ResponseEntity<ApiResponse<ProductSearchResponse>> searchProducts(
            @AuthenticationPrincipal UUID userId,
            @Valid @RequestBody ProductSearchRequest request) {
        return ResponseEntity.ok(ApiResponse.success(
                recommendationService.searchProducts(userId, request.getQuery())));
    }

    /** 상품 기준 추천은 POST /recommendations/queries 의 baseProductId 로 옮겨 간다. FE 호출을 옮기면 지운다 */
    @Deprecated
    @Operation(summary = "제품 추천 요청 (사용 중단)",
            description = "비동기 처리. 즉시 jobId 반환 후 status 폴링으로 완료 확인. " +
                    "사용 중단. POST /recommendations/queries 에 baseProductId 를 보내는 것으로 대체한다.",
            deprecated = true)
    @PostMapping
    public ResponseEntity<ApiResponse<RecommendationJobResponse>> requestRecommendation(
            @AuthenticationPrincipal UUID userId,
            @Valid @RequestBody RecommendationRequest request) {
        return ResponseEntity.status(HttpStatus.ACCEPTED)
                .body(ApiResponse.success(recommendationService.requestRecommendation(userId, request)));
    }

    @Operation(
            summary = "추가 질문 답변",
            description = "되묻는 중(NEEDS_CLARIFICATION)인 job 에 답을 보내 같은 job 을 이어서 진행한다. 202 뒤에는 다시 상태 조회를 폴링한다. " +
                    "answers 의 키는 clarify.fields[].key(budget, bundleSteps, category, baseProduct)와 자유 답변 text. " +
                    "되묻는 중이 아니면 409 CLARIFY_NOT_REQUIRED, 답이 하나도 없으면 422 VALIDATION_ERROR."
    )
    @PostMapping("/{jobId}/clarifications")
    public ResponseEntity<ApiResponse<ClarificationResponse>> answerClarification(
            @AuthenticationPrincipal UUID userId,
            @PathVariable UUID jobId,
            @Valid @RequestBody ClarificationRequest request) {
        return ResponseEntity.status(HttpStatus.ACCEPTED)
                .body(ApiResponse.success(recommendationJobService.answerClarification(userId, jobId, request)));
    }

    @Operation(
            summary = "추천 진행 상태 조회",
            description = "1초 간격 폴링 권장. status 가 COMPLETED 가 되면 결과 조회를 1회 호출한다. " +
                    "자연어 추천 job 은 scenario(판정 전 null), steps(진행 단계), clarify(NEEDS_CLARIFICATION 일 때만)를 더해 내린다. " +
                    "상품 기준 추천 job 은 기존 필드(jobId, status, step, progress)만 내린다."
    )
    @GetMapping("/{jobId}/status")
    public ResponseEntity<ApiResponse<RecommendationStatusResponse>> getStatus(
            @AuthenticationPrincipal UUID userId,
            @PathVariable UUID jobId) {
        return ResponseEntity.ok(ApiResponse.success(recommendationService.getStatus(userId, jobId)));
    }

    @Operation(
            summary = "추천 결과 조회",
            description = "status=COMPLETED 확인 후 1회 호출. 아직 완료되지 않았으면 409 JOB_NOT_COMPLETED. " +
                    "자연어 추천 job 은 검색 결과, 결과 보고서, 조건 수정, 예산 세트가 모두 같은 형식으로 내려오고 scenario 로 화면을 고른다. " +
                    "breakdown 은 항목 수가 바뀔 수 있다. 상품 기준 추천 job 은 기존 형식 그대로다."
    )
    @GetMapping("/{jobId}")
    public ResponseEntity<ApiResponse<RecommendationResultBody>> getResult(
            @AuthenticationPrincipal UUID userId,
            @PathVariable UUID jobId) {
        return ResponseEntity.ok(ApiResponse.success(recommendationService.getResult(userId, jobId)));
    }

    @Operation(
            summary = "세트 교체 후보 조회",
            description = "예산 세트의 한 칸을 바꿀 때 고를 수 있는 후보와 바꿨을 때의 총액을 적합도순으로 돌려준다. " +
                    "bundleIndex 는 1부터. slotKey 는 추천 결과의 bundles[].slots[].slotKey. " +
                    "selectable 은 예산 안이면 true 이고, 아니면 overBudgetBy 에 초과 금액을 준다. " +
                    "예산이 없는 결과면 budget, remaining 은 null 이고 모두 선택할 수 있다. " +
                    "job, 조합, 칸이 없거나 칸별 후보가 없거나 비어 있으면 404 NOT_FOUND."
    )
    @GetMapping("/{jobId}/bundles/{bundleIndex}/slots/{slotKey}/options")
    public ResponseEntity<ApiResponse<BundleSlotOptionsResponse>> getBundleSlotOptions(
            @AuthenticationPrincipal UUID userId,
            @PathVariable UUID jobId,
            @PathVariable int bundleIndex,
            @PathVariable String slotKey) {
        return ResponseEntity.ok(ApiResponse.success(bundleOptionService.getOptions(userId, jobId, bundleIndex, slotKey)));
    }

    @Operation(
            summary = "세트 제품 교체",
            description = "예산 세트의 한 칸을 교체 후보 조회에서 고른 제품으로 바꾸고 총액과 총점을 다시 계산한다. 다른 조합은 그대로 둔다. " +
                    "지금 제품을 다시 고르면 저장하지 않고 지금 조합을 돌려준다. 교체하면 예산을 넘으면 422 BUNDLE_OVER_BUDGET. " +
                    "job, 조합, 칸이 없거나 후보에 없는 제품이면 404 NOT_FOUND."
    )
    @PatchMapping("/{jobId}/bundles/{bundleIndex}")
    public ResponseEntity<ApiResponse<BundleSwapResponse>> swapBundleProduct(
            @AuthenticationPrincipal UUID userId,
            @PathVariable UUID jobId,
            @PathVariable int bundleIndex,
            @Valid @RequestBody BundleSwapRequest request) {
        return ResponseEntity.ok(ApiResponse.success(bundleOptionService.swap(userId, jobId, bundleIndex, request)));
    }

    @Operation(
            summary = "조건 추가 선택지 조회",
            description = "'어떤 조건을 더할까요?' 시트에 보여줄 지금 조건 칩과 고를 수 있는 조건. " +
                    "지금 조건은 결과 상단의 조건 칩과 같고, 결과가 아직 없으면 빈 배열. " +
                    "frequent=true 는 최근 30일 동안 두 번 이상 고른 조건이라 앞쪽에 보여 준다."
    )
    @GetMapping("/{jobId}/refinement-options")
    public ResponseEntity<ApiResponse<RefinementOptionsResponse>> getRefinementOptions(
            @AuthenticationPrincipal UUID userId,
            @PathVariable UUID jobId) {
        return ResponseEntity.ok(ApiResponse.success(recommendationRefineService.getOptions(userId, jobId)));
    }

    @Operation(
            summary = "조건 추가 (재탐색)",
            description = "지금 결과에 조건을 더해 후보를 다시 찾는다. 새 job 이 만들어지고 parentJobId 로 이어진다. " +
                    "새 jobId 로 상태 폴링 후 결과 조회한다. presetKeys 와 freeText 가 모두 비었으면 422 VALIDATION_ERROR, " +
                    "직전 job 이 아직 끝나지 않았으면 409 JOB_NOT_COMPLETED."
    )
    @PostMapping("/{jobId}/refinements")
    public ResponseEntity<ApiResponse<RefinementResponse>> refine(
            @AuthenticationPrincipal UUID userId,
            @PathVariable UUID jobId,
            @Valid @RequestBody RefinementRequest request) {
        return ResponseEntity.status(HttpStatus.ACCEPTED)
                .body(ApiResponse.success(recommendationRefineService.refine(userId, jobId, request)));
    }

    @Operation(
            summary = "조건 수정 이력 조회",
            description = "처음 검색부터 지금까지의 조건 수정 단계를 오래된 순으로 돌려준다. jobId 는 이력 중 아무 job 이나 된다. " +
                    "직전 job 쪽으로만 올라가므로 그 job 뒤에 더한 단계와 갈라져 나간 단계는 넣지 않는다. " +
                    "detail 은 처음 검색이면 검색 문장, 나머지는 직전 단계와 달라진 조건이다. " +
                    "되돌리기 API 는 따로 없고, 원하는 단계의 jobId 로 추천 결과를 조회한다. suggestion 은 항상 null."
    )
    @GetMapping("/{jobId}/refinements/history")
    public ResponseEntity<ApiResponse<RefinementHistoryResponse>> getRefinementHistory(
            @AuthenticationPrincipal UUID userId,
            @PathVariable UUID jobId) {
        return ResponseEntity.ok(ApiResponse.success(recommendationRefineService.getHistory(userId, jobId)));
    }

    @Operation(
            summary = "추천 피드백 등록",
            description = "결과 카드의 좋아요(UP)/별로예요(DOWN)와 이유를 저장한다. 같은 job 의 같은 제품에 다시 보내면 덮어쓴다. " +
                    "reasonTags 는 DOWN 일 때만 저장한다(TOO_EXPENSIVE, NOT_MY_SKIN, BAD_REVIEWS). " +
                    "comment 는 직접 쓴 이유로 DOWN 일 때만 저장하고, AI 가 읽어 이유로 옮길 수 있으면 가중치에 반영한다(선택, UTF-16 단위로 300자까지). " +
                    "message 는 토스트 문구이고, 가중치는 AI 가 비동기로 반영해 changeId 는 항상 null. " +
                    "vote 나 reasonTags 값이 목록에 없거나, comment 가 300자를 넘거나, 결과 추천 목록(items)에 없는 제품이면 422 VALIDATION_ERROR."
    )
    @PostMapping("/{jobId}/feedback")
    public ResponseEntity<ApiResponse<FeedbackResponse>> submitFeedback(
            @AuthenticationPrincipal UUID userId,
            @PathVariable UUID jobId,
            @Valid @RequestBody FeedbackRequest request) {
        return ResponseEntity.status(HttpStatus.CREATED)
                .body(ApiResponse.success(recommendationFeedbackService.submit(userId, jobId, request)));
    }
}
