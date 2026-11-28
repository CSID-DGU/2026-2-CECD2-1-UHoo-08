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
import com.capstone.backend.domain.wishlist.dto.WishlistSetResponse;
import com.capstone.backend.domain.wishlist.entity.WishlistSet;
import com.capstone.backend.domain.wishlist.repository.WishlistSetRepository;
import com.capstone.backend.domain.wishlist.service.WishlistSetService.AddResult;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import java.time.OffsetDateTime;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.assertj.core.api.Assertions.tuple;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.argThat;
import static org.mockito.BDDMockito.given;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

@ExtendWith(MockitoExtension.class)
class WishlistSetServiceTest {

    private static final String TONER = "11111111-1111-1111-1111-111111111111";
    private static final String LOTION = "22222222-2222-2222-2222-222222222222";

    @Mock
    WishlistSetRepository wishlistSetRepository;
    @Mock
    BundleOptionService bundleOptionService;
    @Mock
    ProductRepository productRepository;
    @Mock
    UserRepository userRepository;
    @InjectMocks
    WishlistSetService service;

    private final UUID userId = UUID.randomUUID();
    private final UUID jobId = UUID.randomUUID();
    private User user;

    @BeforeEach
    void setUp() {
        user = User.builder().id(userId).name("하림").provider("KAKAO").build();
    }

    private static Product product(String id, String name) {
        return Product.builder().id(UUID.fromString(id)).name(name).brand("브랜드").imageUrl("https://img/" + name).build();
    }

    private void givenBundle(List<Slot> slots) {
        Bundle bundle = new Bundle(1, null, "균형형", "두 단계 점수가 고르게 높아요", 48200, 1800, 176, slots);
        given(bundleOptionService.findBundle(userId, jobId, 1))
                .willReturn(new BundleSnapshot(bundle, 50000, "5만원으로 스킨이랑 로션 추천해줘"));
    }

    @Test
    void 조합을_찜하면_찜한_때의_이름_설명_합계와_구성_제품을_남긴다() {
        given(wishlistSetRepository.findByUser_IdAndJobIdAndBundleIndex(userId, jobId, 1)).willReturn(Optional.empty());
        givenBundle(List.of(
                new Slot("skin", "스킨", TONER, "자작나무 토너", 22000, 90),
                new Slot("lotion", "로션", LOTION, "세라마이드 로션", 26200, 86)));
        given(userRepository.findById(userId)).willReturn(Optional.of(user));
        given(productRepository.findAllById(any())).willReturn(List.of(product(TONER, "자작나무 토너"), product(LOTION, "세라마이드 로션")));
        given(wishlistSetRepository.save(any())).willAnswer(invocation -> invocation.getArgument(0));

        AddResult result = service.add(userId, new WishlistSetAddRequest(jobId, 1));

        assertThat(result.created()).isTrue();
        WishlistSetResponse set = result.set();
        assertThat(set.getLabel()).isEqualTo("균형형");
        assertThat(set.getDescription()).isEqualTo("두 단계 점수가 고르게 높아요");
        assertThat(set.getRawQuery()).isEqualTo("5만원으로 스킨이랑 로션 추천해줘");
        assertThat(set.getTotalPrice()).isEqualTo(48200);
        assertThat(set.getBudget()).isEqualTo(50000);
        assertThat(set.getRemaining()).isEqualTo(1800);
        assertThat(set.getTotalScore()).isEqualTo(176);
        assertThat(set.getItemCount()).isEqualTo(2);
        assertThat(set.getItems()).extracting(WishlistSetResponse.Item::getSlotLabel, WishlistSetResponse.Item::getName,
                        WishlistSetResponse.Item::getPrice, WishlistSetResponse.Item::getScore)
                .containsExactly(tuple("스킨", "자작나무 토너", 22000, 90), tuple("로션", "세라마이드 로션", 26200, 86));
    }

    @Test
    void 같은_조합을_다시_찜하면_있던_세트를_돌려준다() {
        WishlistSet existing = WishlistSet.of(user, jobId, 1, "균형형", null, null, 48200, null, OffsetDateTime.now());
        given(wishlistSetRepository.findByUser_IdAndJobIdAndBundleIndex(userId, jobId, 1)).willReturn(Optional.of(existing));

        AddResult result = service.add(userId, new WishlistSetAddRequest(jobId, 1));

        assertThat(result.created()).isFalse();
        assertThat(result.set().getRemaining()).isNull();
        verifyNoInteractions(bundleOptionService);
        verify(wishlistSetRepository, never()).save(any());
    }

    @Test
    void 상품_테이블에_없는_제품은_빼고_칸_순서는_지킨다() {
        given(wishlistSetRepository.findByUser_IdAndJobIdAndBundleIndex(userId, jobId, 1)).willReturn(Optional.empty());
        givenBundle(List.of(
                new Slot("skin", "스킨", "not-a-uuid", "없는 제품", 22000, 90),
                new Slot("lotion", "로션", LOTION, "세라마이드 로션", 26200, 86)));
        given(userRepository.findById(userId)).willReturn(Optional.of(user));
        given(productRepository.findAllById(any())).willReturn(List.of(product(LOTION, "세라마이드 로션")));
        given(wishlistSetRepository.save(any())).willAnswer(invocation -> invocation.getArgument(0));

        WishlistSetResponse set = service.add(userId, new WishlistSetAddRequest(jobId, 1)).set();

        assertThat(set.getItems()).extracting(WishlistSetResponse.Item::getSlotLabel).containsExactly("로션");
        verify(wishlistSetRepository).save(argThat(saved ->
                saved.getItems().size() == 1 && saved.getItems().get(0).getPosition() == 1));
    }

    @Test
    void 담을_제품이_하나도_없으면_404다() {
        given(wishlistSetRepository.findByUser_IdAndJobIdAndBundleIndex(userId, jobId, 1)).willReturn(Optional.empty());
        givenBundle(List.of(new Slot("skin", "스킨", TONER, "자작나무 토너", 22000, 90)));
        given(userRepository.findById(userId)).willReturn(Optional.of(user));
        given(productRepository.findAllById(any())).willReturn(List.of());

        assertThatThrownBy(() -> service.add(userId, new WishlistSetAddRequest(jobId, 1)))
                .isInstanceOf(BusinessException.class)
                .extracting("errorCode").isEqualTo(ErrorCode.NOT_FOUND);
        verify(wishlistSetRepository, never()).save(any());
    }

    @Test
    void 내_세트가_아니면_상세와_해제는_404다() {
        UUID setId = UUID.randomUUID();
        given(wishlistSetRepository.findByIdAndUser_Id(setId, userId)).willReturn(Optional.empty());

        assertThatThrownBy(() -> service.get(userId, setId)).isInstanceOf(BusinessException.class);
        assertThatThrownBy(() -> service.remove(userId, setId)).isInstanceOf(BusinessException.class);
        verify(wishlistSetRepository, never()).delete(any());
    }
}
