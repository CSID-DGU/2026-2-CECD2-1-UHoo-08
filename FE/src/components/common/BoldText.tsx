/**
 * "**키워드**" 로 감싼 부분만 굵게 그린다. 서버의 한 줄 요약(items[].summary)이 이 모양으로 온다.
 * 짝이 안 맞는 별표는 글자 그대로 둔다.
 */
export function BoldText({ text, boldClassName = "font-semibold" }: { text: string; boldClassName?: string }) {
  const parts = text.split(/\*\*(.+?)\*\*/g);
  return (
    <>
      {parts.map((part, index) =>
        index % 2 === 1 ? (
          <strong key={index} className={boldClassName}>
            {part}
          </strong>
        ) : (
          part
        ),
      )}
    </>
  );
}
