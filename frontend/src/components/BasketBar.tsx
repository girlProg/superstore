import { basketCount, type BasketItems } from "../basket/store";
import { useBasketPricing } from "../basket/useBasketPricing";
import { Link } from "./Link";
import { Price } from "./Price";

export function BasketBar({ items }: { items: BasketItems }) {
  const count = basketCount(items);
  const pricing = useBasketPricing(items);
  if (count === 0) return null;
  return (
    <div className="basket-bar">
      <Link className="basket-button" to="/basket">
        <svg aria-hidden="true" viewBox="0 0 24 24" className="basket-button-icon">
          <path d="M4 7h16l-1.5 11a2 2 0 0 1-2 1.8H7.5a2 2 0 0 1-2-1.8Z" />
          <path d="M8 7V6a4 4 0 0 1 8 0v1" />
        </svg>
        <span className="basket-button-words">
          <span className="basket-button-title">View basket</span>
          {pricing.state === "ready" && (
            <span className="basket-button-subtotal">
              <Price price={pricing.data.subtotal} />
            </span>
          )}
        </span>
        <span className="basket-count">{count}</span>
      </Link>
    </div>
  );
}
