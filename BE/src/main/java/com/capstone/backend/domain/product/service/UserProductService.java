package com.capstone.backend.domain.product.service;

import com.capstone.backend.common.exception.BusinessException;
import com.capstone.backend.common.exception.ErrorCode;
import com.capstone.backend.domain.home.enums.HomeRecommendationKind;
import com.capstone.backend.domain.home.service.HomeCardRefresher;
import com.capstone.backend.domain.home.service.HomeResultReader;
import com.capstone.backend.domain.home.service.RoutineCheckBuilder;
import com.capstone.backend.domain.product.dto.request.UserProductCreateRequest;
import com.capstone.backend.domain.product.dto.request.UserProductUpdateRequest;
import com.capstone.backend.domain.product.dto.response.UserProductCreateResponse;
import com.capstone.backend.domain.product.dto.response.UserProductDeleteResponse;
import com.capstone.backend.domain.product.dto.response.UserProductListResponse;
import com.capstone.backend.domain.product.dto.response.UserProductListResponse.Item;
import com.capstone.backend.domain.product.dto.response.UserProductUpdateResponse;
import com.capstone.backend.domain.product.entity.PhotoRecognition;
import com.capstone.backend.domain.product.entity.Product;
import com.capstone.backend.domain.product.entity.UserProduct;
import com.capstone.backend.domain.product.enums.RegistrationSource;
import com.capstone.backend.domain.product.enums.ReplaceStatus;
import com.capstone.backend.domain.product.enums.UsageType;
import com.capstone.backend.domain.product.enums.UserProductFilter;
import com.capstone.backend.domain.product.enums.UserProductSort;
import com.capstone.backend.domain.product.enums.UserProductStatus;
import com.capstone.backend.domain.product.service.ReplaceCalculator.Estimate;
import com.capstone.backend.domain.product.repository.ProductRepository;
import com.capstone.backend.domain.product.repository.UserProductRepository;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.OffsetDateTime;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.function.Function;
import java.util.stream.Collectors;

/**
 * 보유 제품(user_products). 산 제품 한 통마다 한 줄이고, 다시 사면 새 줄을 넣는다.
 *
 * 좋아요(wishlists)와 온보딩의 자주 사용하는 제품(frequently_used_products)은 여기서 건드리지 않는다.
 */
@Slf4j
@Service
@RequiredArgsConstructor
public class UserProductService {

    /** 쓰는 중인 행을 제품당 하나로 묶는 유니크 인덱스 */
    private static final String ACTIVE_ONCE_INDEX = "user_products_active_once";

    private final UserProductRepository userProductRepository;
    private final ProductRepository productRepository;
    private final PhotoRecognitionService photoRecognitionService;
    private final HomeResultReader homeResultReader;
    private final HomeCardRefresher homeCardRefresher;

    /**
     * 쓰는 중인 보유 제품으로 등록한다. 예전에 다 썼거나 버린 행은 되살리지 않고 그대로 둔다.
     * 사진으로 등록하면 인식 원본을 옮겨, 사용자가 고친 최종값과 비교해 인식 정확도를 잴 수 있게 한다.
     */
    @Transactional
    public UserProductCreateResponse create(UUID userId, UserProductCreateRequest request) {
        Product product = productRepository.findById(request.getProductId())
                .orElseThrow(() -> new BusinessException(ErrorCode.PRODUCT_NOT_FOUND));

        if (userProductRepository.existsByUserIdAndProductIdAndUsageType(userId, product.getId(), UsageType.USING)) {
            throw new BusinessException(ErrorCode.ALREADY_REGISTERED);
        }

        PhotoRecognition recognition = request.getRecognitionId() == null
                ? null
                : photoRecognitionService.getUsable(userId, toRecognitionId(request.getRecognitionId()));

        UserProduct userProduct = UserProduct.builder()
                .userId(userId)
                .productId(product.getId())
                .usageType(UsageType.USING)
                .openedAt(request.getOpenedAt() != null ? request.getOpenedAt() : LocalDate.now())
                .expiryDate(request.getExpiryDate())
                .paoMonths(request.getPaoMonths())
                .manufacturedAt(request.getManufacturedAt())
                .remainingPct(request.getRemainingPct())
                // 인식 결과로 등록했으면 사진 경로다. 정확도를 잴 때 경로를 기준으로 나누므로 요청 값보다 우선한다
                .source(recognition != null ? RegistrationSource.PHOTO : request.getSource())
                .recognizedRaw(recognition != null ? recognition.getRaw() : null)
                .createdAt(LocalDateTime.now())
                .updatedAt(OffsetDateTime.now())
                .build();

        UserProduct saved = saveAndFlush(userProduct);
        refreshHomeCards(userId);
        return new UserProductCreateResponse(saved.getId(), product.getId(), product.getName(), List.of());
    }

    /** 쓰는 중인 제품이 바뀌면 루틴 점검과 환경 카드가 둘 다 달라진다 */
    private void refreshHomeCards(UUID userId) {
        homeCardRefresher.refreshRoutine(userId);
        homeCardRefresher.refreshEnv(userId);
    }

    /**
     * 보유 제품 수정. 대상은 path 의 행 하나이고, 보낸 필드만 바꾼다.
     * 다 씀은 다 쓴 날(없으면 오늘)을 남기고 잔량을 0 으로 둔다. 쓰는 중으로 되돌릴 때 같은 제품을 쓰는 중인 다른 통이 있으면 막는다.
     */
    @Transactional
    public UserProductUpdateResponse update(UUID userId, UUID userProductId, UserProductUpdateRequest request) {
        return update(userId, userProductId, request, LocalDate.now());
    }

    UserProductUpdateResponse update(UUID userId, UUID userProductId, UserProductUpdateRequest request, LocalDate today) {
        UserProduct userProduct = getMine(userId, userProductId);
        UsageType before = userProduct.getUsageType();
        userProduct.updateInfo(request.getRemainingPct(), request.getOpenedAt(), request.getExpiryDate(),
                request.getPaoMonths());

        UserProductStatus status = request.getStatus();
        if (status == UserProductStatus.FINISHED
                || (status == null && userProduct.getUsageType() == UsageType.USED && request.getFinishedAt() != null)) {
            LocalDate finishedAt = request.getFinishedAt() != null ? request.getFinishedAt()
                    : userProduct.getFinishedAt() != null ? userProduct.getFinishedAt()
                    : today;
            userProduct.finish(finishedAt);
        } else if (status == UserProductStatus.DISCARDED) {
            userProduct.discard();
        } else if (status == UserProductStatus.USING && userProduct.getUsageType() != UsageType.USING) {
            if (userProductRepository.existsByUserIdAndProductIdAndUsageTypeAndIdNot(
                    userId, userProduct.getProductId(), UsageType.USING, userProduct.getId())) {
                throw new BusinessException(ErrorCode.ALREADY_REGISTERED);
            }
            userProduct.reuse();
        }
        userProduct.touch(OffsetDateTime.now());

        UserProduct saved = saveAndFlush(userProduct);
        // 쓰는 중인 제품이 달라질 때만 카드가 바뀐다
        if ((before == UsageType.USING) != (saved.getUsageType() == UsageType.USING)) {
            refreshHomeCards(userId);
        }
        return new UserProductUpdateResponse(saved.getId(), UserProductStatus.from(saved.getUsageType()),
                saved.getRemainingPct());
    }

    /**
     * 잘못 등록한 보유 제품을 지운다. path 의 행 하나만 지우고 같은 제품의 다른 통 기록은 남긴다.
     * 다 쓴 제품은 지우지 않고 수정(FINISHED)으로 기록을 남긴다.
     */
    @Transactional
    public UserProductDeleteResponse delete(UUID userId, UUID userProductId) {
        UserProduct userProduct = getMine(userId, userProductId);
        userProductRepository.delete(userProduct);
        if (userProduct.getUsageType() == UsageType.USING) {
            refreshHomeCards(userId);
        }
        return new UserProductDeleteResponse(userProduct.getId());
    }

    /**
     * 보유 제품 목록. 교체 시기는 저장하지 않고 조회할 때 계산한다.
     * 교체 필요도순은 계산값으로 정렬하므로 이 사용자의 해당 상태 행을 모두 읽어 정렬한 뒤 페이지로 자른다.
     * 충돌 문구와 배너는 루틴 점검 결과에서 만든다. 결과가 없거나 지난 결과면 비워 둔다.
     *
     * @param page 1부터 시작
     */
    @Transactional(readOnly = true)
    public UserProductListResponse list(UUID userId, UserProductFilter filter, UserProductSort sort, int page, int size) {
        return list(userId, filter, sort, page, size, LocalDate.now());
    }

    UserProductListResponse list(UUID userId, UserProductFilter filter, UserProductSort sort, int page, int size,
                                 LocalDate today) {
        List<UserProduct> rows = userProductRepository.findByUserIdAndUsageTypeIn(userId, filter.usageTypes());
        Map<UUID, Product> products = productRepository.findAllById(
                        rows.stream().map(UserProduct::getProductId).distinct().toList()).stream()
                .collect(Collectors.toMap(Product::getId, Function.identity()));

        List<Listed> listed = rows.stream()
                .filter(row -> products.containsKey(row.getProductId()))
                .map(row -> {
                    Product product = products.get(row.getProductId());
                    Estimate estimate = ReplaceCalculator.estimate(startedAt(row), row.getExpiryDate(),
                            row.getPaoMonths(), product.getCategory(), today);
                    return new Listed(row, product, estimate);
                })
                .sorted(comparator(sort))
                .toList();

        ProductConflicts conflicts = conflictsOf(userId);
        List<Item> items = listed.stream()
                .skip((long) (page - 1) * size)
                .limit(size)
                .map(l -> l.toItem(conflicts.textOf(l.row().getId())))
                .toList();
        return new UserProductListResponse(items, conflicts.summary(), listed.size());
    }

    /** 루틴 점검 화면과 같은 기준으로 읽는다. 점검 뒤에 쓰는 제품이 달라졌으면 점검 전으로 본다 */
    private ProductConflicts conflictsOf(UUID userId) {
        return homeResultReader.find(userId, HomeRecommendationKind.ROUTINE)
                .map(card -> RoutineCheckBuilder.build(card.result(),
                        new HashSet<>(userProductRepository.findIdsByUserIdAndUsageType(userId, UsageType.USING))))
                .map(ProductConflicts::from)
                .orElseGet(ProductConflicts::none);
    }

    /** 경과 비율의 기준일. 개봉일이 없는 예전 행은 구매일, 그것도 없으면 등록일 */
    static LocalDate startedAt(UserProduct row) {
        if (row.getOpenedAt() != null) {
            return row.getOpenedAt();
        }
        if (row.getPurchasedAt() != null) {
            return row.getPurchasedAt();
        }
        return row.getCreatedAt().toLocalDate();
    }

    private static Comparator<Listed> comparator(UserProductSort sort) {
        Comparator<Listed> recent = Comparator.comparing((Listed l) -> l.row().getCreatedAt()).reversed();
        if (sort == UserProductSort.RECENT) {
            return recent;
        }
        return Comparator.comparingInt((Listed l) -> replaceUrgency(l.estimate().status()))
                .thenComparing(Comparator.comparingInt((Listed l) -> l.estimate().progress()).reversed())
                .thenComparing(recent);
    }

    /** 작을수록 급하다 */
    private static int replaceUrgency(ReplaceStatus status) {
        return switch (status) {
            case EXPIRED -> 0;
            case SOON -> 1;
            case OK -> 2;
        };
    }

    private record Listed(UserProduct row, Product product, Estimate estimate) {
        Item toItem(String conflictText) {
            return new Item(row.getId(), product.getId(), product.getName(), product.getBrand(),
                    product.getImageUrl(), row.getOpenedAt(), row.getRemainingPct(),
                    estimate.status(), estimate.text(), estimate.progress(), conflictText);
        }
    }

    /** 내 보유 제품 행. 없거나 남의 것이면 존재 여부를 드러내지 않도록 같은 404 */
    private UserProduct getMine(UUID userId, UUID userProductId) {
        return userProductRepository.findById(userProductId)
                .filter(row -> row.getUserId().equals(userId))
                .orElseThrow(() -> new BusinessException(ErrorCode.USER_PRODUCT_NOT_FOUND));
    }

    /**
     * 쓰는 중인 행은 제품당 하나다. 미리 확인했어도 그사이 다른 요청이 같은 제품을 쓰는 중으로 만들면
     * 유니크 인덱스에 걸리므로, 그 경우만 ALREADY_REGISTERED 로 바꾼다.
     */
    private UserProduct saveAndFlush(UserProduct userProduct) {
        try {
            return userProductRepository.saveAndFlush(userProduct);
        } catch (DataIntegrityViolationException e) {
            if (!String.valueOf(e.getMostSpecificCause().getMessage()).contains(ACTIVE_ONCE_INDEX)) {
                throw e;
            }
            log.warn("[UserProduct] 쓰는 중인 같은 제품이 동시에 생김: productId={}", userProduct.getProductId());
            throw new BusinessException(ErrorCode.ALREADY_REGISTERED);
        }
    }

    private static UUID toRecognitionId(String recognitionId) {
        try {
            return UUID.fromString(recognitionId);
        } catch (IllegalArgumentException e) {
            throw new BusinessException(ErrorCode.RECOGNITION_NOT_FOUND);
        }
    }
}
