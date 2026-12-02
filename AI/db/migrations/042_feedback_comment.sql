-- 042_feedback_comment.sql
--
-- 추천 피드백에서 사용자가 직접 쓴 이유를 남긴다.
--
-- AI 가 글을 읽어 이유 태그로 옮길 수 있는 것을 가중치에 반영한다.
-- BE 는 켤 때 칼럼이 있는지 확인하고 AI 는 이 칼럼을 읽으므로, 이 SQL 을 먼저 실행하고
-- BE 와 AI 를 배포한다.
--
-- 여러 번 실행해도 결과가 같다.

ALTER TABLE recommendation_feedback
    ADD COLUMN IF NOT EXISTS comment VARCHAR(300);

COMMENT ON COLUMN recommendation_feedback.comment IS
  '별로예요일 때 사용자가 직접 쓴 이유. 안 썼으면 NULL';
