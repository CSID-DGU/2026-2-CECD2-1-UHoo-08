import { ExternalLink } from "lucide-react";

interface StorePriceRowProps {
  storeName: string;
  price: number | null;
  isLowest: boolean;
  purchaseUrl: string | null;
}

/** 구매처 한 줄. 갈 주소가 있으면 누를 때 새 탭으로 연다 */
export function StorePriceRow({ storeName, price, isLowest, purchaseUrl }: StorePriceRowProps) {
  const className = `flex items-center justify-between gap-3 rounded-xl px-4 py-3 ${
    isLowest ? "border border-primary-100 bg-primary-50" : "bg-gray-100"
  }`;

  const content = (
    <>
      <span className="flex items-center gap-2">
        <span className="text-body2 text-gray-500">{storeName}</span>
        {isLowest && (
          <span className="rounded-full bg-primary-700 px-2 py-0.5 text-[11px] text-white">최저</span>
        )}
      </span>
      <span className="flex shrink-0 items-center gap-2">
        <span className={`text-body2 ${isLowest ? "font-semibold text-primary-500" : "text-gray-500"}`}>
          {price == null ? "—" : `${price.toLocaleString("ko-KR")}원`}
        </span>
        {purchaseUrl && <ExternalLink aria-hidden="true" className="h-4 w-4 text-gray-300" strokeWidth={1.8} />}
      </span>
    </>
  );

  if (!purchaseUrl) {
    return <div className={className}>{content}</div>;
  }
  return (
    <a className={className} href={purchaseUrl} target="_blank" rel="noopener noreferrer">
      {content}
    </a>
  );
}
