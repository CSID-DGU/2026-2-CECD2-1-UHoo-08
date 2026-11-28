package com.capstone.backend.domain.wishlist.repository;

import com.capstone.backend.domain.wishlist.entity.WishlistSet;
import org.springframework.data.jpa.repository.EntityGraph;
import org.springframework.data.jpa.repository.JpaRepository;

import java.util.List;
import java.util.Optional;
import java.util.UUID;

public interface WishlistSetRepository extends JpaRepository<WishlistSet, UUID> {

    Optional<WishlistSet> findByUser_IdAndJobIdAndBundleIndex(UUID userId, UUID jobId, int bundleIndex);

    @EntityGraph(attributePaths = {"items", "items.product"})
    List<WishlistSet> findByUser_IdOrderByCreatedAtDesc(UUID userId);

    @EntityGraph(attributePaths = {"items", "items.product"})
    Optional<WishlistSet> findByIdAndUser_Id(UUID id, UUID userId);
}
