package com.capstone.backend.domain.wishlist.entity;

import com.capstone.backend.domain.product.entity.Product;
import jakarta.persistence.*;
import lombok.AccessLevel;
import lombok.Getter;
import lombok.NoArgsConstructor;

import java.util.UUID;

/** 찜한 세트의 구성 제품 하나(wishlist_set_items). 가격과 점수는 찜한 때의 값이다 */
@Entity
@Table(name = "wishlist_set_items")
@Getter
@NoArgsConstructor(access = AccessLevel.PROTECTED)
public class WishlistSetItem {

    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    @Column(name = "id")
    private UUID id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "set_id", nullable = false)
    private WishlistSet set;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "product_id", nullable = false)
    private Product product;

    /** 조합 안 칸 순서. 0부터 */
    @Column(name = "position", nullable = false)
    private int position;

    /** 칸 이름. 칸 정보가 없던 결과면 null */
    @Column(name = "slot_label", columnDefinition = "text")
    private String slotLabel;

    @Column(name = "price")
    private Integer price;

    /** 0~100 */
    @Column(name = "score")
    private Integer score;

    public static WishlistSetItem of(WishlistSet set, Product product, int position, String slotLabel,
                                     Integer price, Integer score) {
        WishlistSetItem item = new WishlistSetItem();
        item.set = set;
        item.product = product;
        item.position = position;
        item.slotLabel = slotLabel;
        item.price = price;
        item.score = score;
        return item;
    }
}
