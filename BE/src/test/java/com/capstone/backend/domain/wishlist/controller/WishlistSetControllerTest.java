package com.capstone.backend.domain.wishlist.controller;

import com.capstone.backend.common.exception.BusinessException;
import com.capstone.backend.common.exception.ErrorCode;
import com.capstone.backend.common.exception.GlobalExceptionHandler;
import com.capstone.backend.domain.wishlist.dto.WishlistSetAddRequest;
import com.capstone.backend.domain.wishlist.dto.WishlistSetListResponse;
import com.capstone.backend.domain.wishlist.dto.WishlistSetResponse;
import com.capstone.backend.domain.wishlist.service.WishlistSetService;
import com.capstone.backend.domain.wishlist.service.WishlistSetService.AddResult;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.http.MediaType;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.method.annotation.AuthenticationPrincipalArgumentResolver;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

import java.time.OffsetDateTime;
import java.util.Collections;
import java.util.List;
import java.util.UUID;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.BDDMockito.given;
import static org.mockito.BDDMockito.willThrow;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@ExtendWith(MockitoExtension.class)
class WishlistSetControllerTest {

    @Mock
    WishlistSetService wishlistSetService;
    @InjectMocks
    WishlistSetController controller;

    MockMvc mockMvc;

    private final UUID userId = UUID.randomUUID();
    private final UUID jobId = UUID.randomUUID();
    private final UUID setId = UUID.randomUUID();

    @BeforeEach
    void setUp() {
        mockMvc = MockMvcBuilders.standaloneSetup(controller)
                .setControllerAdvice(new GlobalExceptionHandler())
                .setCustomArgumentResolvers(new AuthenticationPrincipalArgumentResolver())
                .build();
        SecurityContextHolder.getContext().setAuthentication(
                new UsernamePasswordAuthenticationToken(userId, null, Collections.emptyList()));
    }

    @AfterEach
    void tearDown() {
        SecurityContextHolder.clearContext();
    }

    private WishlistSetResponse set() {
        return new WishlistSetResponse(setId, jobId, 1, "균형형", "두 단계 점수가 고르게 높아요",
                "5만원으로 스킨이랑 로션 추천해줘", 48200, 50000, 1800, 176, 2, OffsetDateTime.now(), List.of(
                new WishlistSetResponse.Item(UUID.randomUUID(), "자작나무 토너", "라운드랩", null, "스킨", 22000, 90),
                new WishlistSetResponse.Item(UUID.randomUUID(), "세라마이드 로션", "일리윤", null, "로션", 26200, 86)));
    }

    private String body(String bundleIndex) {
        return "{\"jobId\":\"" + jobId + "\",\"bundleIndex\":" + bundleIndex + "}";
    }

    @Test
    void 새로_찜하면_201과_세트를_돌려준다() throws Exception {
        given(wishlistSetService.add(eq(userId), any(WishlistSetAddRequest.class))).willReturn(new AddResult(set(), true));

        mockMvc.perform(post("/wishlists/sets").contentType(MediaType.APPLICATION_JSON).content(body("1")))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.data.setId").value(setId.toString()))
                .andExpect(jsonPath("$.data.label").value("균형형"))
                .andExpect(jsonPath("$.data.remaining").value(1800))
                .andExpect(jsonPath("$.data.items[0].slotLabel").value("스킨"))
                .andExpect(jsonPath("$.data.items[1].price").value(26200));
    }

    @Test
    void 이미_찜한_조합이면_200이다() throws Exception {
        given(wishlistSetService.add(eq(userId), any(WishlistSetAddRequest.class))).willReturn(new AddResult(set(), false));

        mockMvc.perform(post("/wishlists/sets").contentType(MediaType.APPLICATION_JSON).content(body("1")))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.setId").value(setId.toString()));
    }

    @Test
    void 조합_번호가_1보다_작으면_422다() throws Exception {
        mockMvc.perform(post("/wishlists/sets").contentType(MediaType.APPLICATION_JSON).content(body("0")))
                .andExpect(status().isUnprocessableEntity());
        verifyNoInteractions(wishlistSetService);
    }

    @Test
    void 목록은_세트와_개수를_돌려준다() throws Exception {
        given(wishlistSetService.list(userId)).willReturn(new WishlistSetListResponse(List.of(set()), 1));

        mockMvc.perform(get("/wishlists/sets"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.total").value(1))
                .andExpect(jsonPath("$.data.sets[0].itemCount").value(2));
    }

    @Test
    void 없는_세트의_상세는_404다() throws Exception {
        given(wishlistSetService.get(userId, setId)).willThrow(new BusinessException(ErrorCode.NOT_FOUND));

        mockMvc.perform(get("/wishlists/sets/{setId}", setId))
                .andExpect(status().isNotFound());
    }

    @Test
    void 해제하면_200이다() throws Exception {
        mockMvc.perform(delete("/wishlists/sets/{setId}", setId))
                .andExpect(status().isOk());
        verify(wishlistSetService).remove(userId, setId);
    }

    @Test
    void 없는_세트를_해제하면_404다() throws Exception {
        willThrow(new BusinessException(ErrorCode.NOT_FOUND)).given(wishlistSetService).remove(userId, setId);

        mockMvc.perform(delete("/wishlists/sets/{setId}", setId))
                .andExpect(status().isNotFound());
    }
}
