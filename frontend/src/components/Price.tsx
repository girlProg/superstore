import { priceParts } from "../format";

export function Price({ price }: { price: string }) {
  const { naira, kobo } = priceParts(price);
  return (
    <span className="price">
      <span className="currency">₦</span>
      {naira}
      {kobo !== null && (
        <sup>
          {/* Read out and copied as 700.50, drawn as 700 with a raised 50. */}
          <span className="unseen">.</span>
          {kobo}
        </sup>
      )}
    </span>
  );
}
