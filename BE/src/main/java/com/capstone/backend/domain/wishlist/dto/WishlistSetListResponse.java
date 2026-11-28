package com.capstone.backend.domain.wishlist.dto;

import lombok.AllArgsConstructor;
import lombok.Getter;

import java.util.List;

/** 찜한 세트 목록. 최근에 찜한 순 */
@Getter
@AllArgsConstructor
public class WishlistSetListResponse {
    private List<WishlistSetResponse> sets;
    private int total;
}
