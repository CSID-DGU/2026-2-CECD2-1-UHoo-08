# 사용자 맥락 골든셋 생성 기록

`eval/golden/compatibility/pairs_v1.jsonl`(30쌍), `eval/golden/env/needs_v1.jsonl`(6건),
`eval/golden/bundle/requests_v1.jsonl`(10건)을 만든 방법이다. Claude Code 가 아래 지시를 받아 만들었다.
평가는 `python -m eval.run_context_eval` 가 돈다.

## 지시

```
B 파트(사용자 맥락)의 세 부품을 평가할 골든셋을 만든다. 정답은 지금 규칙을 보고 베끼지 말고,
화장품 성분 · 날씨 안내에서 일반적으로 말하는 기준으로 붙인다. 규칙이 다루지 못하는 경우도 일부러 넣는다.

성분 궁합 30쌍 (check: exact)
- 입력은 성분 원문 두 개. 영문 · 약어 표기(Retinol, Glycolic Acid, BHA, Niacinamide, 시카)를 섞어
  별칭 정규화까지 같이 본다
- 등급은 AVOID(함께 쓰지 않기) · SEPARATE(시간대 나누기) · OK
- 레티노이드 + 각질 제거 산, 레티노이드 + 비타민C, 산 성분끼리, 흔히 괜찮다고 하는 조합(나이아신아마이드 +
  비타민C 등)을 고루 넣는다
- 규칙 표(040_ingredient_seed.sql)에 없지만 안내에서 주의하라고 하는 쌍을 tags 에 uncovered 로 표시해 넣는다
  (벤조일퍼옥사이드 + 레티놀 · 비타민C, AHA 두 가지)

4주 환경 6건 (check: exact)
- 입력은 28일 하루 집계(env_daily 와 같은 칸). 기대는 필요한 기능 키 목록
- 기능 키는 rules/env_needs.py 의 다섯 가지(UV_PROTECT, MOISTURE, SOOTHING, LIP_CARE, MATTE_BASE)
- 한여름 · 한겨울 건조 · 봄 황사 · 평범한 가을 · 관측이 적은 경우 5건은 패턴을 정해 만든다
  (평범한 날을 깔고 그 위에 특정 날씨 며칠을 덮는다. 시드를 고정해 다시 만들어도 같다)
- 실데이터 1건: 서울 2026-11-01~28 의 실제 env_daily

예산 세트 10건 (check: property)
- 입력은 합성 페르소나 · 총예산 · 구성 단계. 기대는 결과가 지켜야 할 성질
  bundles_non_empty, slots_filled(모든 조합이 모든 단계를 채움), totals_match_items, distinct_bundles,
  all_within_budget 또는 over_budget_flagged, excludes_owned, no_avoid_with_owned
- 충돌 성분 보유자 · 예산이 빠듯한 사람 · 보유 제품이 없는 사람 · 예산 안 조합이 없는 요청 · 2~5단계 ·
  스킨케어가 아닌 카테고리(쿠션 · 립밤)를 고루 넣는다
- 순위나 특정 제품은 정답으로 두지 않는다

split 은 레코드마다 dev 또는 test. 리포트 수치는 test 로 낸다.
```

## 정한 것과 그 이유

- **정답을 규칙과 따로 붙였다.** 규칙을 보고 정답을 쓰면 100%가 나와도 아무것도 말해 주지 않는다.
  성분 궁합의 uncovered 3쌍은 지금 규칙으로는 틀리는 것이 정상이고, 규칙 표가 어디까지 다루는지 보여 준다.
- **환경의 기대는 날씨 → 화장품 상식으로 붙였지만 기능 키와 기준값은 규칙과 같은 정의를 쓴다.** "자외선 강한 날이
  며칠이면 자외선 차단이 필요한가" 같은 경계는 규칙(rules/env_needs.py)의 값을 따랐다. 그래서 env 는 경계를
  정하는 평가라기보다 패턴별로 의도한 기능이 나오는지 확인하는 회귀 시험에 가깝다.
- **예산 세트는 성질만 본다.** 합성 사용자에게 "정답 세트"는 없다. 예산 · 단계 · 보유 · 충돌을 지키는지만 본다.
  예산을 얼마나 알차게 쓰는지는 성질에 넣지 않았다(리포트에 관찰로 적는다).
- **환경 기능 키는 아직 정해지지 않았다.** API 명세는 UV_PROTECT · SOOTHING · BARRIER 세 가지다. 키를 명세에
  맞추면 needs_v2 로 새로 만든다(이 파일은 고치지 않는다).
