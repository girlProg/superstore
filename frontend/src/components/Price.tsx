import type { Product } from "../api/types";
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

// FR-12: a cut price shows beside the old price, struck through, with the
// percentage off. Outside the cut's dates the backend sends no cut price at all.
export function ProductPrice({
  product,
}: {
  product: Pick<Product, "price" | "cut_price" | "percent_off">;
}) {
  const { price, cut_price: cutPrice, percent_off: percentOff } = product;
  if (cutPrice === null) {
    return <Price price={price} />;
  }
  return (
    <span className="price-cut">
      <span className="price-cut-row">
        <Price price={cutPrice} />
        <span className="price-old">
          <Price price={price} />
        </span>
      </span>
      {percentOff !== null && <span className="percent-off">{percentOff}% off</span>}
    </span>
  );
}
