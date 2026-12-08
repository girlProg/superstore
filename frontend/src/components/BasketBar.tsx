import { Link } from "./Link";

export function BasketBar({ count }: { count: number }) {
  if (count === 0) return null;
  return (
    <div className="basket-bar">
      <Link className="basket-button" to="/basket">
        Basket <span className="basket-count">{count}</span>
      </Link>
    </div>
  );
}
