-- 044_replace_review_chunks.sql
--
-- 리뷰 조각 여러 개를 의미 단위 행들로 한 번에 바꾼다.
--
-- scripts.split_review_units 는 감성이 비어 있는 조각을 의미 단위로 나눠, 상품 하나씩
-- 새 단위 행을 넣고 옛 조각을 지운다. 넣기와 지우기를 따로 보내면 그 사이에 연결이
-- 끊겼을 때 옛 조각과 새 단위가 함께 남고, 다음 실행에서 옛 조각을 다시 나눠 단위가
-- 중복된다. 함수 하나로 부르면 한 트랜잭션이라 둘 다 되거나 둘 다 되지 않는다.
--
-- 이 SQL 을 먼저 실행하고 다시 적재 스크립트를 돌린다. 적용 전에 돌리면 함수가 없어
-- 상품마다 실패하고, DB 는 바뀌지 않는다. 여러 번 실행해도 결과가 같다.

CREATE OR REPLACE FUNCTION replace_review_chunks(
    old_ids  UUID[],
    new_rows JSONB
)
RETURNS INT
LANGUAGE plpgsql
AS $$
DECLARE
    넣은_수  INT;
    지운_수  INT;
BEGIN
    INSERT INTO review_embeddings (product_id, review_text, embedding, source, sentiment)
    SELECT (r->>'product_id')::UUID,
           r->>'review_text',
           (r->>'embedding')::vector,
           r->>'source',
           (r->>'sentiment')::SMALLINT
      FROM jsonb_array_elements(new_rows) AS r;
    GET DIAGNOSTICS 넣은_수 = ROW_COUNT;

    -- 아직 감성이 비어 있는 옛 조각만 지운다. 그 사이 다른 실행이 이미 바꾼 조각이 있으면
    -- 지운 수가 모자라고, 그대로 두면 단위가 중복되므로 전체를 되돌린다.
    DELETE FROM review_embeddings
     WHERE id = ANY(old_ids) AND sentiment IS NULL;
    GET DIAGNOSTICS 지운_수 = ROW_COUNT;

    IF 지운_수 <> cardinality(old_ids) THEN
        RAISE EXCEPTION '옛 조각 % 개 중 % 개만 지울 수 있어 되돌렸다', cardinality(old_ids), 지운_수;
    END IF;

    RETURN 넣은_수;
END;
$$;

GRANT EXECUTE ON FUNCTION replace_review_chunks(UUID[], JSONB) TO service_role;

COMMENT ON FUNCTION replace_review_chunks IS
  '감성이 비어 있는 옛 리뷰 조각을 지우고 새 의미 단위 행을 넣는다. 한 트랜잭션이라 둘 다 되거나 둘 다 되지 않는다. 넣은 행 수를 돌려준다';
