package com.capstone.backend.domain.wishlist.service;

import com.capstone.backend.common.exception.BusinessException;
import com.capstone.backend.common.exception.ErrorCode;
import com.capstone.backend.domain.product.entity.Product;
import com.capstone.backend.domain.product.repository.ProductRepository;
import com.capstone.backend.domain.recommendation.dto.response.RecommendationResultV2Response.Bundle;
import com.capstone.backend.domain.recommendation.dto.response.RecommendationResultV2Response.Slot;
import com.capstone.backend.domain.recommendation.service.BundleOptionService;
import com.capstone.backend.domain.recommendation.service.BundleOptionService.BundleSnapshot;
import com.capstone.backend.domain.user.entity.User;
import com.capstone.backend.domain.user.repository.UserRepository;
import com.capstone.backend.domain.wishlist.dto.WishlistSetAddRequest;
import com.capstone.backend.domain.wishlist.dto.WishlistSetListResponse;
import com.capstone.backend.domain.wishlist.dto.WishlistSetResponse;
import com.capstone.backend.domain.wishlist.entity.WishlistSet;
import com.capstone.backend.domain.wishlist.entity.WishlistSetItem;
import com.capstone.backend.domain.wishlist.repository.WishlistSetRepository;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.OffsetDateTime;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.UUID;
import java.util.function.Function;
import java.util.stream.Collectors;

/**
 * 예산 세트 조합을 세트로 찜한다.
 *
 * 조합은 예산 세트 화면이 받은 것과 같은 변환으로 찾고, 찜한 때의 이름, 설명, 합계와 구성 제품을 남긴다.
 * 같은 결과의 같은 조합을 다시 찜하면 새로 만들지 않고 있던 세트를 돌려준다.
 */
@Service
@RequiredArgsConstructor
public class WishlistSetService {

    private final WishlistSetRepository wishlistSetRepository;
    private final BundleOptionService bundleOptionService;
    private final ProductRepository productRepository;
    private final UserRepository userRepository;

    /** 찜한 세트와, 이번에 새로 만들었는지 */
    public record AddResult(WishlistSetResponse set, boolean created) {
    }

    @Transactional
    public AddResult add(UUID userId, WishlistSetAddRequest request) {
        int bundleIndex = request.getBundleIndex();
        var existing = wishlistSetRepository.findByUser_IdAndJobIdAndBundleIndex(userId, request.getJobId(), bundleIndex);
        if (existing.isPresent()) {
            return new AddResult(WishlistSetResponse.from(existing.get()), false);
        }

        BundleSnapshot snapshot = bundleOptionService.findBundle(userId, request.getJobId(), bundleIndex);
        Bundle bundle = snapshot.bundle();
        User user = userRepository.findById(userId).orElseThrow(WishlistSetService::notFound);
        WishlistSet set = WishlistSet.of(user, request.getJobId(), bundleIndex, bundle.getLabel(),
                bundle.getDescription(), snapshot.rawQuery(), bundle.getTotal(), snapshot.budget(), OffsetDateTime.now());

        Map<String, Product> products = productsOf(bundle.getSlots());
        int position = 0;
        for (Slot slot : bundle.getSlots()) {
            // 한 칸이라도 빠지면 구성과 합계가 어긋나므로 세트를 남기지 않는다
            Product product = products.get(slot.getProductId());
            if (product == null) {
                throw notFound();
            }
            set.addItem(WishlistSetItem.of(set, product, position, slot.getLabel(), slot.getPrice(), slot.getScore()));
            position++;
        }
        if (set.getItems().isEmpty()) {
            throw notFound();
        }
        return new AddResult(WishlistSetResponse.from(wishlistSetRepository.save(set)), true);
    }

    @Transactional(readOnly = true)
    public WishlistSetListResponse list(UUID userId) {
        List<WishlistSetResponse> sets = wishlistSetRepository.findByUser_IdOrderByCreatedAtDesc(userId).stream()
                .map(WishlistSetResponse::from)
                .toList();
        return new WishlistSetListResponse(sets, sets.size());
    }

    @Transactional(readOnly = true)
    public WishlistSetResponse get(UUID userId, UUID setId) {
        return WishlistSetResponse.from(find(userId, setId));
    }

    @Transactional
    public void remove(UUID userId, UUID setId) {
        wishlistSetRepository.delete(find(userId, setId));
    }

    private WishlistSet find(UUID userId, UUID setId) {
        return wishlistSetRepository.findByIdAndUser_Id(setId, userId).orElseThrow(WishlistSetService::notFound);
    }

    /** 칸의 제품. 제품 id 가 UUID 가 아니거나 상품 테이블에 없으면 맵에 없다 */
    private Map<String, Product> productsOf(List<Slot> slots) {
        List<UUID> ids = slots.stream()
                .map(Slot::getProductId)
                .filter(Objects::nonNull)
                .map(WishlistSetService::uuidOrNull)
                .filter(Objects::nonNull)
                .toList();
        return productRepository.findAllById(ids).stream()
                .collect(Collectors.toMap(product -> product.getId().toString(), Function.identity()));
    }

    private static UUID uuidOrNull(String value) {
        try {
            return UUID.fromString(value);
        } catch (IllegalArgumentException e) {
            return null;
        }
    }

    private static BusinessException notFound() {
        return new BusinessException(ErrorCode.NOT_FOUND);
    }
}
