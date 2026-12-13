package com.capstone.backend.domain.home.repository;

import com.capstone.backend.domain.product.entity.Product;
import com.capstone.backend.domain.product.repository.ProductRepository;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;

import java.time.LocalDate;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.stream.Collectors;

import static org.assertj.core.api.Assertions.assertThat;

/**
 * 요즘 뜨는 제품 쿼리를 실제 DB 에서 돌려 순서를 확인한다. 읽기만 한다.
 * 쿼리를 돌릴 테스트 DB 가 없어 접속 주소가 없는 CI 에서는 건너뛴다.
 */
@SpringBootTest
@EnabledIfEnvironmentVariable(named = "SPRING_DATASOURCE_URL", matches = ".+")
class TrendTopQueryTest {

    @Autowired
    ProductTrendDailyRepository productTrendDailyRepository;
    @Autowired
    ProductRepository productRepository;

    @Test
    void 지수_합이_같으면_리뷰가_많은_제품이_앞이고_개수를_줄여도_순서가_같다() {
        LocalDate to = LocalDate.now();
        LocalDate from = to.minusDays(29);
        List<TrendScoreSum> all = productTrendDailyRepository.findTopScoreSums(from, to, Pageable.unpaged());
        Map<UUID, Integer> reviewCounts = productRepository.findAll().stream()
                .collect(Collectors.toMap(Product::getId, p -> p.getReviewCount() == null ? 0 : p.getReviewCount()));

        assertThat(all).isNotEmpty();
        assertThat(all).extracting(TrendScoreSum::productId).doesNotHaveDuplicates();
        assertThat(all).isSortedAccordingTo(Comparator.comparing(TrendScoreSum::total).reversed()
                .thenComparing(sum -> reviewCounts.getOrDefault(sum.productId(), 0), Comparator.reverseOrder()));
        assertThat(productTrendDailyRepository.findTopScoreSums(from, to, PageRequest.of(0, 20)))
                .isEqualTo(all.subList(0, Math.min(20, all.size())));
    }
}
