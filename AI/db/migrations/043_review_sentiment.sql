-- 043_review_sentiment.sql
--
-- 리뷰 조각마다 긍정, 중립, 부정을 남긴다.
--
-- 후기 점수는 질의와 가까운 리뷰 조각을 본다. "정말 촉촉해요"와 "촉촉하다더니 건조해요"는
-- 둘 다 "촉촉" 질의와 가까워서, 가까운 정도만 보면 부정 후기도 점수를 올린다.
-- 조각마다 감성을 미리 분류해 두고 점수에서 부호로 쓴다.
--
-- 분류는 scripts.classify_review_sentiment 가 일괄로 채운다. 새로 적재한 조각은 NULL 로
-- 들어오고, 스크립트를 다시 돌리면 채워진다.
--
-- 지금 배포된 코드도 그대로 돈다. match_reviews 의 인자는 같고, 반환에 칸만 하나 늘었다.
-- 이 SQL 을 먼저 실행하고 AI 를 배포한다. 여러 번 실행해도 결과가 같다.

ALTER TABLE review_embeddings
    ADD COLUMN IF NOT EXISTS sentiment SMALLINT
        CHECK (sentiment IN (-1, 0, 1));

COMMENT ON COLUMN review_embeddings.sentiment IS
  '리뷰 조각의 감성. 1 긍정, 0 중립 또는 사용 경험이 아닌 정보, -1 부정, NULL 아직 분류 안 함';

-- 반환 칸이 바뀌면 CREATE OR REPLACE 로는 바꿀 수 없어 지우고 다시 만든다.
DROP FUNCTION IF EXISTS match_reviews(vector, UUID, INT);

CREATE FUNCTION match_reviews(
    query_embedding   vector(1024),
    target_product_id UUID,
    match_count       INT DEFAULT 10
)
RETURNS TABLE (
    review_id   UUID,
    review_text TEXT,
    similarity  FLOAT,
    sentiment   SMALLINT
)
LANGUAGE plpgsql
AS $$
BEGIN
    PERFORM set_config('hnsw.ef_search', '40', true);

    RETURN QUERY
    SELECT
        re.id,
        re.review_text,
        1 - (re.embedding <=> query_embedding) AS similarity,
        re.sentiment
    FROM review_embeddings re
    WHERE re.product_id = target_product_id
    ORDER BY re.embedding <=> query_embedding
    LIMIT match_count;
END;
$$;

GRANT EXECUTE ON FUNCTION match_reviews(vector, UUID, INT) TO service_role;

COMMENT ON FUNCTION match_reviews IS
  '특정 상품의 리뷰 중 질의 벡터와 가장 가까운 N개를 감성과 함께 반환. 후기 점수 계산용';

-- 분류 결과를 한 번에 저장한다. 조각마다 UPDATE 를 보내면 조각 수만큼 왕복이 생긴다.
CREATE OR REPLACE FUNCTION set_review_sentiments(
    ids  UUID[],
    vals SMALLINT[]
)
RETURNS INT
LANGUAGE sql
AS $$
    WITH updated AS (
        UPDATE review_embeddings r
           SET sentiment = v.val
          FROM unnest(ids, vals) AS v(id, val)
         WHERE r.id = v.id
        RETURNING 1
    )
    SELECT count(*)::INT FROM updated;
$$;

GRANT EXECUTE ON FUNCTION set_review_sentiments(UUID[], SMALLINT[]) TO service_role;

COMMENT ON FUNCTION set_review_sentiments IS
  '리뷰 조각 id 와 감성 값을 같은 순서의 배열로 받아 한 번에 저장한다. 바꾼 행 수를 돌려준다';
