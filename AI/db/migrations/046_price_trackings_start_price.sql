-- 가격 추적을 시작할 때의 현재 최저가
--
-- 이번 달 절약 금액은 추적을 시작할 때의 가격에서 달성한 때의 가격을 빼서 구한다.
-- 가격 기록(price_histories)은 하루에 한 번만 남기므로, 그날 아침 기록 뒤에 가격이 바뀌고 추적을
-- 시작하면 기록에서는 시작할 때의 가격을 알 수 없다. 그래서 추적마다 따로 남긴다.
-- 이 열이 생기기 전에 시작한 추적은 시작할 때의 가격을 알 수 없어 비워 두고, 절약 금액에 더하지 않는다.

ALTER TABLE price_trackings ADD COLUMN IF NOT EXISTS start_price INTEGER;

COMMENT ON COLUMN price_trackings.start_price IS
  '추적을 시작할 때의 현재 최저가(원). 그때 가격이 없었거나 열이 생기기 전에 시작한 추적은 NULL';
