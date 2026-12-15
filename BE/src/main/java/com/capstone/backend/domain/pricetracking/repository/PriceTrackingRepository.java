package com.capstone.backend.domain.pricetracking.repository;

import com.capstone.backend.domain.pricetracking.entity.PriceTracking;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import org.springframework.transaction.annotation.Transactional;

import java.time.LocalDateTime;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

public interface PriceTrackingRepository extends JpaRepository<PriceTracking, UUID> {

    List<PriceTracking> findByUserIdOrderByCreatedAtDesc(UUID userId);

    boolean existsByUserIdAndProductId(UUID userId, UUID productId);

    /** 가격 확인 배치에서 쓴다. 제품과 사용자를 함께 읽어 추적마다 따로 조회하지 않는다 */
    @Query("SELECT pt FROM PriceTracking pt JOIN FETCH pt.product JOIN FETCH pt.user")
    List<PriceTracking> findAllWithProductAndUser();

    long countByUserId(UUID userId);

    @Query("SELECT pt FROM PriceTracking pt WHERE pt.id = :id AND pt.user.id = :userId")
    Optional<PriceTracking> findByIdAndUserId(@Param("id") UUID id, @Param("userId") UUID userId);

    /**
     * 이번 달에 목표가를 달성한 추적에서 아낀 금액의 합.
     * 추적을 시작한 날 이후 처음 기록한 가격에서 현재 최저가를 뺀다. 시작할 때의 기록이 없는 추적은 더하지 않는다.
     */
    @Query(value = """
            SELECT COALESCE(SUM(GREATEST(start_price.price - p.lowest_price, 0)), 0)
            FROM price_trackings pt
            JOIN products p ON p.product_id = pt.product_id
            JOIN LATERAL (
                SELECT ph.price
                FROM price_histories ph
                WHERE ph.product_id = pt.product_id
                  AND ph.recorded_at >= DATE_TRUNC('day', pt.created_at)
                ORDER BY ph.recorded_at ASC
                LIMIT 1
            ) start_price ON true
            WHERE pt.user_id = :userId
              AND pt.is_achieved = true
              AND pt.achieved_at >= :monthStart
            """, nativeQuery = true)
    Long calculateMonthlySavings(@Param("userId") UUID userId,
                                 @Param("monthStart") LocalDateTime monthStart);

    @Modifying
    @Transactional
    @Query("DELETE FROM PriceTracking pt WHERE pt.id = :trackingId AND pt.user.id = :userId")
    int deleteByIdAndUserId(@Param("trackingId") UUID trackingId,
                            @Param("userId") UUID userId);

    /**
     * 목표가 달성으로 바꾼다. 달성 관련 열만 고친다.
     * 배치가 읽은 뒤 사용자가 목표가를 낮췄거나 이미 달성된 추적이면 바꾸지 않고 0을 돌려준다.
     */
    @Modifying
    @Transactional
    @Query(value = """
            UPDATE price_trackings
            SET is_achieved = true, achieved_at = :at, updated_at = :at
            WHERE id = :trackingId AND is_achieved = false AND target_price >= :price
            """, nativeQuery = true)
    int markAchieved(@Param("trackingId") UUID trackingId,
                     @Param("price") int price,
                     @Param("at") LocalDateTime at);

    @Modifying
    @Transactional
    @Query(value = """
            UPDATE price_trackings
            SET target_price = COALESCE(:targetPrice, target_price),
                alert_enabled = COALESCE(:alertEnabled, alert_enabled),
                updated_at = now()
            WHERE id = :trackingId AND user_id = :userId
            """, nativeQuery = true)
    int updateTracking(@Param("trackingId") UUID trackingId,
                       @Param("userId") UUID userId,
                       @Param("targetPrice") Integer targetPrice,
                       @Param("alertEnabled") Boolean alertEnabled);
}
