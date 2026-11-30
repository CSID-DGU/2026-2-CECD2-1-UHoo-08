import type { TargetProfile } from "../../api/recommendationQueryApi";
import type { OtherProfile } from "./OtherProfileForm";

const RELATION: Record<string, TargetProfile["relation"]> = {
  엄마: "MOM",
  아빠: "DAD",
  "아이 · 아기": "CHILD",
  "친구 선물": "FRIEND",
};
const PERSONAL_COLOR: Record<string, TargetProfile["personalColor"]> = {
  "웜톤 · 봄 웜": "SPRING_WARM",
  "쿨톤 · 여름 쿨": "SUMMER_COOL",
  "뮤트 · 가을 뮤트": "AUTUMN_MUTE",
  "쿨톤 · 겨울 쿨": "WINTER_COOL",
};
const SKIN_TYPE: Record<string, TargetProfile["skinType"]> = {
  건성: "DRY",
  중성: "NORMAL",
  지성: "OILY",
  복합성: "COMBINATION",
  수부지: "OILY_DEHYDRATED",
};
const CONCERN: Record<string, NonNullable<TargetProfile["skinConcerns"]>[number]> = {
  민감성: "SENSITIVE",
  속건조: "DEHYDRATED",
  "주름/탄력": "WRINKLE",
  "미백/잡티": "BRIGHTENING",
  모공: "PORE",
};

/** 화면에서 고른 값을 BE 가 받는 enum 으로 바꾼다. 고르지 않은 항목은 보내지 않는다 */
export function toTargetProfile(profile: OtherProfile): TargetProfile {
  return {
    relation: RELATION[profile.recipient] ?? "CUSTOM",
    personalColor: profile.personalColor
      ? PERSONAL_COLOR[profile.personalColor]
      : "UNKNOWN",
    skinType: SKIN_TYPE[profile.skinType],
    skinConcerns: profile.concerns
      .map((concern) => CONCERN[concern])
      .filter((value): value is NonNullable<typeof value> => Boolean(value)),
  };
}

/** 결과 배너에 보여 줄 칩. "뮤트 · 가을 뮤트" 처럼 긴 값은 뒤쪽만 쓴다 */
export function otherProfileChips(profile: OtherProfile): string[] {
  return [
    profile.skinType,
    ...profile.concerns,
    profile.personalColor.split(" · ").pop() ?? "",
  ].filter(Boolean);
}

