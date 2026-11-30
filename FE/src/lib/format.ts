/** 12900 → "12,900원". 값이 없으면 fallback(기본 null) */
export function won(value: number | null | undefined): string | null;
export function won(value: number | null | undefined, fallback: string): string;
export function won(value: number | null | undefined, fallback: string | null = null) {
  return value == null ? fallback : `${value.toLocaleString("ko-KR")}원`;
}

/**
 * 마지막 글자에 받침이 있으면 withFinal, 없으면 without. 한글이 아니면 without.
 * 예: josa("조건 일치", "이", "가") → "가", josa("예산 적합", "은", "는") → "은"
 */
export function josa(word: string, withFinal: string, without: string) {
  const code = word.charCodeAt(word.length - 1) - 0xac00;
  return code >= 0 && code <= 11171 && code % 28 !== 0 ? withFinal : without;
}
