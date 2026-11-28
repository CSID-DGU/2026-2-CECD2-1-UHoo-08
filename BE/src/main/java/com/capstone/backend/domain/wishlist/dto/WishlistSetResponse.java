package com.capstone.backend.domain.wishlist.dto;

import com.capstone.backend.domain.product.entity.Product;
import com.capstone.backend.domain.wishlist.entity.WishlistSet;
import com.capstone.backend.domain.wishlist.entity.WishlistSetItem;
import lombok.AllArgsConstructor;
import lombok.Getter;

import java.time.OffsetDateTime;
import java.util.List;
import java.util.Objects;
import java.util.UUID;

/** 찜한 세트 하나. 목록과 상세가 같은 모양이다. 값은 찜한 때의 것이다 */
@Getter
@AllArgsConstructor
public class WishlistSetResponse {
    private UUID setId;
    /** 조합을 가져온 예산 세트 결과. 결과가 지워졌으면 null */
    private UUID jobId;
    private int bundleIndex;
    /** 조합 이름. 예: 균형형 */
    private String label;
    /** 조합 설명. 없으면 null */
    private String description;
    /** 사용자가 검색한 문장 */
    private String rawQuery;
    private int totalPrice;
    /** 질의의 총예산. 없으면 null */
    private Integer budget;
    /** 예산 - 합계. 예산이 없으면 null */
    private Integer remaining;
    /** 구성 제품 점수의 합 */
    private int totalScore;
    private int itemCount;
    private OffsetDateTime createdAt;
    /** 칸 순서대로 */
    private List<Item> items;

    @Getter
    @AllArgsConstructor
    public static class Item {
        private UUID productId;
        private String name;
        private String brand;
        private String imageUrl;
        /** 칸 이름. 예: 스킨. 칸 정보가 없던 결과면 null */
        private String slotLabel;
        private Integer price;
        /** 0~100 */
        private Integer score;
    }

    public static WishlistSetResponse from(WishlistSet set) {
        List<Item> items = set.getItems().stream().map(WishlistSetResponse::item).toList();
        int totalScore = items.stream().map(Item::getScore).filter(Objects::nonNull).mapToInt(Integer::intValue).sum();
        return new WishlistSetResponse(set.getId(), set.getJobId(), set.getBundleIndex(), set.getLabel(),
                set.getDescription(), set.getRawQuery(), set.getTotalPrice(), set.getBudget(),
                set.getBudget() == null ? null : set.getBudget() - set.getTotalPrice(),
                totalScore, items.size(), set.getCreatedAt(), items);
    }

    private static Item item(WishlistSetItem item) {
        Product product = item.getProduct();
        return new Item(product.getId(), product.getName(), product.getBrand(), product.getImageUrl(),
                item.getSlotLabel(), item.getPrice(), item.getScore());
    }
}
