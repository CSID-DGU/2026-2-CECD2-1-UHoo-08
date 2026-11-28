-- 041_wishlist_sets.sql
--
-- 예산 세트 결과의 조합 하나를 세트로 찜한다.
--
-- 조합은 추천 결과(recommendation_jobs.result) 안에만 있고, 칸 교체로 바뀌기도 한다.
-- 찜한 때의 조합을 그대로 보여 주려고 이름, 설명, 합계와 구성 제품을 따로 남긴다.
-- 세트에 담은 제품은 일반 찜(wishlists)에 넣지 않는다. 카테고리별 찜 개수와 섞이지 않게 하기 위해서다.
--
-- 행은 BE 만 만든다. 여러 번 실행해도 결과가 같다.

CREATE TABLE IF NOT EXISTS wishlist_sets (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id       UUID NOT NULL REFERENCES users (id) ON DELETE CASCADE,
  job_id        UUID REFERENCES recommendation_jobs (id) ON DELETE SET NULL,
  bundle_index  INT  NOT NULL CHECK (bundle_index >= 1),
  label         TEXT NOT NULL,
  description   TEXT,
  raw_query     TEXT,
  total_price   INT  NOT NULL CHECK (total_price >= 0),
  budget        INT  CHECK (budget >= 0),
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

COMMENT ON COLUMN wishlist_sets.job_id IS
  '조합을 가져온 예산 세트 결과. 결과가 지워져도 세트는 남긴다';
COMMENT ON COLUMN wishlist_sets.bundle_index IS
  '결과 안 조합 순서. 1부터. 같은 결과의 같은 조합은 한 번만 찜한다';
COMMENT ON COLUMN wishlist_sets.label IS
  '조합 이름. 예: 균형형, 스킨 집중형';
COMMENT ON COLUMN wishlist_sets.raw_query IS
  '사용자가 검색한 문장. 예: 5만원으로 스킨이랑 로션 추천해줘';
COMMENT ON COLUMN wishlist_sets.budget IS
  '질의의 총예산. 없으면 NULL';

-- 같은 조합을 다시 담으면 새로 만들지 않고 있던 세트를 돌려준다.
CREATE UNIQUE INDEX IF NOT EXISTS uq_wishlist_sets_bundle
  ON wishlist_sets (user_id, job_id, bundle_index);

-- 찜한 세트 목록을 최근 순으로 읽는다.
CREATE INDEX IF NOT EXISTS idx_wishlist_sets_user ON wishlist_sets (user_id, created_at DESC);


CREATE TABLE IF NOT EXISTS wishlist_set_items (
  id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  set_id      UUID NOT NULL REFERENCES wishlist_sets (id) ON DELETE CASCADE,
  product_id  UUID NOT NULL REFERENCES products (product_id),
  position    INT  NOT NULL CHECK (position >= 0),
  slot_label  TEXT,
  price       INT  CHECK (price >= 0),
  score       INT,
  UNIQUE (set_id, position)
);

COMMENT ON COLUMN wishlist_set_items.product_id IS
  '구성 제품. 찜한 때의 구성과 합계가 어긋나지 않게, 세트에 담긴 제품은 지울 수 없다';
COMMENT ON COLUMN wishlist_set_items.position IS
  '조합 안 칸 순서. 0부터';
COMMENT ON COLUMN wishlist_set_items.slot_label IS
  '칸 이름. 예: 스킨, 로션. 칸 정보가 없던 결과면 NULL';
COMMENT ON COLUMN wishlist_set_items.price IS
  '찜한 때의 가격';
COMMENT ON COLUMN wishlist_set_items.score IS
  '찜한 때의 제품 점수(0~100)';
