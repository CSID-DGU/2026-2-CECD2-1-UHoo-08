-- 사진 인식에서 포장의 영문 제품명과 견줄 영문 제품명
--
-- 사진 속 영문 이름을 한글로 옮겨 견주면 옮기는 방법이 여러 가지라(쥬시/주시, 래스팅/라스팅)
-- 정확도가 낮다. 마스터의 한글 이름을 한 번만 영문으로 바꿔 두고 영문끼리 견준다.
-- 값은 scripts/translate_product_names.py 가 채운다. 비어 있는 상품은 한글 이름으로만 견준다.

ALTER TABLE products ADD COLUMN IF NOT EXISTS name_en TEXT;

COMMENT ON COLUMN products.name_en IS
  '사진 인식 비교용 영문 제품명. 브랜드 제외. 화면에 보이지 않는다';

CREATE OR REPLACE FUNCTION set_product_names_en(
    ids   UUID[],
    names TEXT[]
)
RETURNS INT
LANGUAGE sql
AS $$
    WITH updated AS (
        UPDATE products p
           SET name_en = v.name_en
          FROM unnest(ids, names) AS v(id, name_en)
         WHERE p.product_id = v.id
        RETURNING 1
    )
    SELECT count(*)::INT FROM updated;
$$;

GRANT EXECUTE ON FUNCTION set_product_names_en(UUID[], TEXT[]) TO service_role;

COMMENT ON FUNCTION set_product_names_en IS
  '상품 id 와 영문 제품명을 같은 순서의 배열로 받아 한 번에 저장한다. 바꾼 행 수를 돌려준다';
