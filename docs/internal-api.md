# BE ↔ AI 내부 API

BE 가 AI 서버를 부르는 경로 목록이다. 값의 정확한 모양은 아래 두 파일이 기준이고,
이 문서는 그 둘을 한눈에 보기 위한 표다. **셋 중 하나를 고치면 나머지도 같이 고친다.**

- AI: `AI/contracts/internal_api.py`
- BE: `BE/.../common/ai/dto/AiInternalDtos.java`

경로별 요청과 응답 예시는 `docs/internal-api-fixtures/` 에 있다. 계약을 바꿀 때는 예시를 먼저 고치고 코드를 고친다.
AI 는 `AI/tests/v2/test_internal_api_fixtures.py`, BE 는 `AiContractTest` 로 같은 예시를 자기 계약과 비교한다.

## 경로

| 경로 | 방식 | 요청 | 응답 | 쓰는 곳 |
| --- | --- | --- | --- | --- |
| `POST /internal/agent/run/v2` | 비동기 202 | `jobId` `userId` `rawQuery?` `baseProductId?` (둘 중 하나 필수) `basis` `targetProfile?` `parentJobId?` | `Accepted` | 검색, 조건 수정, 상품 평가 |
| `POST /internal/agent/clarify` | 비동기 202 | `jobId` `answer` | `Accepted` | 되묻기 답변 |
| `POST /internal/products/recognize-photos` | 동기 | `nameImage?` `dateImage?` (둘 중 하나 필수) | `candidates[]` `expiryDate?` `paoMonths?` `mfgDate?` `raw` | 사진 등록 |
| `POST /internal/home/run` | 비동기 202 | `userId` `kind` | `Accepted` | 홈 카드 일일 배치 |
| `POST /internal/feedback/apply` | 비동기 202 | `userId` | `Accepted` | 피드백 저장 뒤 |
| `POST /internal/compatibility/check` | 동기 | `userId` `productId` | `level` `pairs[]` `userProductId` `ingredientA` `ingredientB` `level` `advice?` `schedule?` | 상품 상세, 보유 제품 등록의 궁합 확인 |

`baseProductId` 가 있으면 문장을 해석하지 않고 평가 경로(S1)로 바로 간다. 되묻지도 않는다.
`rawQuery` 가 함께 와도 조건으로 읽지 않는다.
`baseProductId` 와 `parentJobId` 는 함께 보낼 수 없다(422). 조건 수정은 기준 상품 없이 보낸다.

기존 `/internal/agent/run`(ReAct)과 `/internal/search` 는 그대로 둔다. v2 가 그 역할을
대신할 때까지 현재 서비스가 돌아야 한다.

## 비동기와 동기

**비동기**는 202 만 돌려주고 끝난다. 결과는 응답이 아니라 DB 로 간다.

- 추천 실행·되묻기 → `recommendation_jobs`
- 홈 카드 → `home_recommendations`
- 피드백 반영 → `user_preference_weights`

BE 는 202 를 받은 뒤 job 을 조회해 진행 상태를 본다. 응답을 기다리면 추천 한 번에
수십 초를 붙잡게 된다.

호출이 실패해도 BE 는 예외를 올리지 않는다. 호출한 쪽은 이미 job 을 만들어 두었고,
여기서 실패로 끝내면 AI 가 그 사이 실행을 시작했을 때 상태가 엇갈린다. 실패는 job 이
진행되지 않는 것으로 드러난다.

**동기**는 화면이 바로 기다리는 호출이다. 사진 인식은 60초, 나머지는 30초로 끊는다.

## job 상태

```
PENDING → IN_PROGRESS → COMPLETED
                      ↘ FAILED
                      ↘ NEEDS_CLARIFICATION → (답변) → IN_PROGRESS → …
```

`NEEDS_CLARIFICATION` 은 **실패가 아니다.** 되묻는 중이라 사용자의 답을 기다리는
상태다. 이 상태의 job 을 정리하면 답을 받아도 이어 돌릴 수 없다.

되묻기는 한 번까지다. 답을 받고도 값이 모자라면 그대로 진행한다.

## 아직 stub 인 경로

궁합 확인(`compatibility/check`)과 홈 카드(`home/run`)가 stub 이다. 응답에 `stub: true` 가 붙는다.

- **동기** 호출은 빈 결과가 온다. 표시를 보지 않으면 "결과 없음"으로 읽고 넘어가게 된다.
  궁합 확인(`compatibility/check`)의 `level=OK` 도 판정 결과가 아니다. 판정하는 코드와 규칙이 아직 없다.
- **비동기** 호출은 job 이 움직이지 않는다. BE 는 `stub` 을 보면 경고 로그를 남긴다.
  홈 카드(`home/run`)는 그 카드의 경로에 꼭 필요한 단계가 아직 없으면 돌리지 않고 stub 으로 응답한다.
  추천 실행(`run/v2`)과 되묻기 답변(`clarify`)도 결과를 조립하는 단계가 없으면 실행을 걸지 않는다.
  job 은 `PENDING` 으로 남고, 멈춘 job 정리 배치가 15분 뒤 `FAILED`(`timeout`)로 바꾼다.

내용을 채우는 쪽은 `AI/api/internal/v2/` 의 해당 파일을 고친다. 파일이 경로별로
나뉘어 있어 여러 사람이 같이 작업해도 충돌하지 않는다.

## 사진 인식

`recognize-photos` 는 보낸 면만 읽는다. 제품명 면은 사진에서 읽은 브랜드와 이름을 상품 목록과
견줘 후보를 고르고, 기한 면은 읽은 값을 규칙으로 확인해 통과한 값만 채운다.

| 필드 | 뜻 |
| --- | --- |
| `candidates[]` `productId` `name` `brand` `imageUrl?` `confidence` | 일치도가 높은 순으로 최대 3개. `confidence` 는 0~1 이다. 일치도가 낮은 상품은 넣지 않아 빈 목록일 수 있다 |
| `expiryDate?` `mfgDate?` | `YYYY-MM-DD`. 연월만 찍힌 사용기한은 그 달 마지막 날이다 |
| `paoMonths?` | 개봉 후 사용 기간(개월) |
| `raw` | 인식 원본. `readText` 가 사진에서 읽은 글자다 |

- 읽지 못했거나 확인을 통과하지 못한 값은 `null` 이다. 추측해서 채우지 않는다.
- `raw` 는 면마다 모양이 다르다. 제품명 면은 `readText` 와 읽은 브랜드, 이름(`brand` `brandEn` `brandKo` `productName` `productNameKo`)을 담는다.
  기한 면은 `readText` 와 모델이 읽은 값(`expiryDate` `expiryText` `mfgDate` `mfgText` `paoMonths` `paoText`), 확인에서 버린 값의 이유(`dropped`)를 담는다.
  두 면을 함께 보내면 제품명 면의 원본에 기한 면의 원본이 `expiry` 로 붙는다.
- 후보가 없거나 기한이 비어 있어도 200 이다. 실패는 상태 코드로 알린다.

| 상태 | 뜻 |
| --- | --- |
| 422 | 사진을 받지 못했거나 열지 못했다 |
| 502 | 사진 모델의 답을 쓸 수 없다 |
| 500 | 그 밖의 실패 (모델 호출 실패 등) |

## 되묻기 결과

되물어야 하면 job 결과의 `clarify` 에 질문과 함께 `missingFields` 를 담는다.

- 값은 `budget.total`, `bundle_steps`, `base_product_ref` 다. 무엇이 비었는지를 뜻하고, 경로가 정해진 뒤 필수 값을 검사한 결과다.
- 필수 값은 다 있는데 요청이 막연해서 묻는 경우에는 빈 목록이다. 이때 무엇을 물을지는 BE 가 정한다.

## 피드백 반영

`feedback/apply` 는 부를 때마다 그 사용자의 신호를 변경 이력(`preference_weight_changes`)으로 옮기고,
되돌리지 않은 변경을 기본 가중치에 더해 `user_preference_weights` 를 다시 쓴다.

- 별로예요에 직접 쓴 글(`comment`)은 LLM 이 이유로 옮기고, 고른 이유와 합친다. 같은 이유는 한 번만 센다. 글을 읽지 못하거나 해당하는 이유가 없으면 고른 이유만 쓴다.
- 이유가 있는 별로예요는 이유별 항목을 올린다. 좋아요와 이유 없는 별로예요는 그 제품에서 점수가 평균보다 높은 항목을 기본값의 10% 만큼 올리거나 내린다.
- 최근 30일 조건 수정에서 같은 선택지를 3번 이상 고르면 패턴으로 반영한다. 반영 중이거나 30일 안에 되돌린 패턴은 다시 만들지 않는다.
- 실패하면 로그만 남긴다. 반영 시각은 변경을 저장한 뒤에 채우므로, 실패한 피드백은 다음 호출이 다시 처리한다. 이때 앞서 들어간 변경은 합산에서 뺀다.

## 조건 수정 결과의 안내

조건 수정(`S7_REFINE`)에서 예산 상한을 지킨 상품이 모자라면, 같은 종류에서 상한을 넘는 상품을 저렴한 순으로 채워 싣는다. "더 저렴하게"를 거듭해 상한이 상품 마스터의 가장 싼 가격보다 낮아져도 결과가 비지 않게 하려는 것이다.

- 예산을 지킨 카드가 앞에 오고, 채운 카드가 뒤에 온다.
- 채운 카드가 하나라도 실리면 결과의 `notice` 에 목록 위에 보여 줄 한 줄 안내를 담는다. 예: `19,000원 이하 제품이 없어, 예산을 넘는 제품 중 저렴한 것을 보여드려요`
- 채운 카드가 없으면 `notice` 는 싣지 않는다.

## 결과 카드의 한 줄 요약

결과 카드(`items[]`, `alternatives[]`, `bundles[].items[]`)는 `reason` 옆에 `summary?` 를 담는다. 점수 분해 옆에 둘 한 줄 요약이다.

- 핵심 키워드 1~3개를 `**키워드**` 로 감싼다. 화면은 이 부분을 굵게 그린다. 다른 마크다운은 쓰지 않는다.
- 별표를 뺀 길이는 50자 이내, 강조 하나는 12자 이내다. 예: `**매트**한 마무리에 **내 피부 적합**까지 높은 쿠션이에요`
- 이유 문장과 같은 LLM 호출에서 받는다. 형식이 틀리거나 LLM 을 부르지 않은 카드는 규칙 요약을 쓴다. 규칙 요약은 점수와 가중치를 곱한 값이 큰 두 항목으로 만든다. 카드 순위를 정한 기준과 같다. 가중치가 0 이거나 점수가 없는 항목은 고르지 않는다. 예: `**내 피부 적합**과 **후기 일치**가 높아요`
- 점수 항목이 없는 카드와 인기 기준(`target` 이 `POPULAR`) 결과는 `null` 이다. 요약이 생기기 전의 결과에는 칸이 없다.
- BE 결과 조회는 `items[].summary` 와 `alternatives[].summary` 로 내려준다. 세트 칸은 점수 분해를 내려주지 않아 요약도 싣지 않는다.

## 브랜드를 말한 검색

"닥터지 크림"처럼 브랜드를 말한 조건 탐색(`S2_SEARCH`)과 조건 수정(`S7_REFINE`)은 그 브랜드 상품만 싣는다.

- 브랜드는 질의 해석 모델이 채우지 않고, 질의에서 이름표(`AI/rules/brand_names.py`)로 찾아 `query_spec.brand` 에 상품 마스터의 브랜드 값(`DR.G`)으로 남긴다. 한글 이름과 영문 이름을 같은 브랜드로 본다. 이름표에 없는 브랜드는 찾지 못해 브랜드 없이 찾던 대로 돈다.
- 결과의 `query.conditions` 맨 앞에 `브랜드 닥터지` 가 온다. 화면은 이것을 조건 칩으로 그린다.
- 조건 수정은 이전 검색의 브랜드를 지킨다. 새 문장이 다른 브랜드를 말하면 그 브랜드로 바꾼다.
- 그 브랜드에 조건에 맞는 상품이 하나도 없으면 브랜드를 빼고 찾는다. 이때 `query.conditions` 에 브랜드가 없고, `notice` 에 안내를 담는다. 예: `닥터지 제품 중 조건에 맞는 것이 없어, 다른 브랜드에서 찾았어요`
- 조건 수정에서 예산 상한 때문에만 그 브랜드 상품이 다 빠지면 브랜드를 지킨다. 위의 "조건 수정 결과의 안내"대로 그 브랜드의 예산 밖 상품으로 채운다.
- 상품 평가와 예산 세트는 브랜드로 좁히지 않는다.

## 홈 카드 결과

홈 카드는 추천 결과(`AI/contracts/result.py`)에 아래 블록을 더 담는다.

| 카드 | 필드 | 뜻 |
| --- | --- | --- |
| `HOME_ENV` | `conditions[]` `key` `label` `basis?` `covered` `coveredBy?` | 요즘 환경에 필요한 기능과 그것을 채운 보유 제품 |
| `HOME_ROUTINE` | `counts` `ok` `separate` `avoid` | 궁합 단계별 쌍의 수 |
| `HOME_ROUTINE` | `pairs[]` `a` `b` `level` `title?` `reason?` | 보유 제품 쌍의 궁합. `level` 은 `OK`, `SEPARATE`, `AVOID` |
| `HOME_ROUTINE` | `replacement?` `replaceTarget` `message?` `items[]` | 바꿀 제품과 대체 후보 |
| `HOME_ROUTINE` | `schedule` `morning[]` `evening[]` `tip?` | 아침, 저녁 사용 순서 |
| `HOME_ROUTINE` | `uncomparedCount` | 비교하지 못한 제품 수 |
| `HOME_ROUTINE` | `checkedUserProductIds[]` | 점검할 때 쓰는 중이던 보유 제품 id 전부. 비교하지 못한 제품도 넣는다 |

`null` 은 아직 분석 전이고, 빈 목록은 분석했지만 해당 항목이 없다는 뜻이다. BE 는 `conditions`, `counts`, `pairs` 가 `null` 이면 카드를 분석 전으로 내려보낸다. `replacement` 만은 바꿀 제품이 없을 때도 `null` 이다. `checkedUserProductIds` 가 없거나 지금 쓰는 제품과 다르면 지난 결과로 보고 역시 분석 전으로 내려보낸다.

## 예산 세트 칸

조합의 제품(`bundles[].items[]`)은 `slotKey?`, `slotLabel?` 로 어느 칸을 채우는지 알린다. 칸 정보가 없는 기존 결과는 BE 가 칸 순서로 처리한다.

세트 교체에 쓸 칸별 후보는 결과가 아니라 job 의 `state_snapshot.bundle_slots` 에 둔다. 조합이 달라도 후보가 같아 job 에 한 벌만 남긴다.

| 필드 | 뜻 |
| --- | --- |
| `slotKey` `label` | 칸 키와 칸 이름 |
| `candidates[]` `productId` `name` `price` `score` | 고를 수 있는 제품. 합계를 다시 계산하므로 `price` 는 필수다 |

## 값 이름

BE·FE 와 주고받는 값은 camelCase 다(`jobId`, `rawQuery`). 그래프 안쪽에서만
snake_case 를 쓴다(`AI/graph/state.py`). 경계를 섞으면 어느 쪽 이름인지 매번
확인해야 한다.

AI 쪽 스키마는 모르는 필드를 거부한다. BE 가 옛 이름으로 보내면 조용히 무시되는
대신 422 가 난다.
