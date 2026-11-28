package com.capstone.backend.domain.wishlist.entity;

import com.capstone.backend.domain.user.entity.User;
import jakarta.persistence.*;
import lombok.AccessLevel;
import lombok.Getter;
import lombok.NoArgsConstructor;

import java.time.OffsetDateTime;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

/**
 * 세트로 찜한 예산 세트 조합(wishlist_sets).
 *
 * 결과의 조합은 칸 교체로 바뀔 수 있어, 찜한 때의 이름, 설명, 합계와 구성 제품을 따로 남긴다.
 */
@Entity
@Table(name = "wishlist_sets")
@Getter
@NoArgsConstructor(access = AccessLevel.PROTECTED)
public class WishlistSet {

    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    @Column(name = "id")
    private UUID id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "user_id", nullable = false)
    private User user;

    /** 조합을 가져온 예산 세트 결과. 결과가 지워지면 null */
    @Column(name = "job_id")
    private UUID jobId;

    /** 결과 안 조합 순서. 1부터 */
    @Column(name = "bundle_index", nullable = false)
    private int bundleIndex;

    @Column(name = "label", nullable = false, columnDefinition = "text")
    private String label;

    @Column(name = "description", columnDefinition = "text")
    private String description;

    /** 사용자가 검색한 문장 */
    @Column(name = "raw_query", columnDefinition = "text")
    private String rawQuery;

    @Column(name = "total_price", nullable = false)
    private int totalPrice;

    /** 질의의 총예산. 없으면 null */
    @Column(name = "budget")
    private Integer budget;

    @Column(name = "created_at", nullable = false)
    private OffsetDateTime createdAt;

    @OneToMany(mappedBy = "set", cascade = CascadeType.ALL, orphanRemoval = true)
    @OrderBy("position ASC")
    private List<WishlistSetItem> items = new ArrayList<>();

    public static WishlistSet of(User user, UUID jobId, int bundleIndex, String label, String description,
                                 String rawQuery, int totalPrice, Integer budget, OffsetDateTime createdAt) {
        WishlistSet set = new WishlistSet();
        set.user = user;
        set.jobId = jobId;
        set.bundleIndex = bundleIndex;
        set.label = label;
        set.description = description;
        set.rawQuery = rawQuery;
        set.totalPrice = totalPrice;
        set.budget = budget;
        set.createdAt = createdAt;
        return set;
    }

    public void addItem(WishlistSetItem item) {
        items.add(item);
    }
}
