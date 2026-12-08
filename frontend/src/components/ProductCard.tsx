import type { Product } from "../api/types";
import { addQuantity, removeOne, useBasketItems } from "../basket/store";
import { Link } from "./Link";
import { Price } from "./Price";
import { QuantityControl } from "./QuantityControl";

function CardAdd({ product }: { product: Product }) {
  const items = useBasketItems();
  const line = items[product.id];
  if (product.out_of_stock) return null;
  return (
    <span className="card-photo-overlay">
      {line === undefined ? (
        <button
          type="button"
          className="round plus"
          aria-label={`Add ${product.name}`}
          onClick={() => {
            addQuantity(product.id, 1);
          }}
        >
          <span aria-hidden="true">+</span>
        </button>
      ) : (
        <QuantityControl
          name={product.name}
          quantity={line.quantity}
          onAdd={() => {
            addQuantity(product.id, 1);
          }}
          onRemoveOne={() => {
            removeOne(product.id);
          }}
        />
      )}
    </span>
  );
}

export function ProductCard({ product }: { product: Product }) {
  return (
    <div className="card-wrap">
      <Link
        className={product.out_of_stock ? "card card-out" : "card"}
        to={`/product/${product.id}`}
      >
        {product.photo === null ? (
          <span className="tile">
            <span className="tile-name">{product.name}</span>
          </span>
        ) : (
          <span className="tile">
            <img src={product.photo} alt="" loading="lazy" />
          </span>
        )}
        <Price price={product.price} />
        <span className="card-name">{product.name}</span>
        {product.size !== "" && <span className="card-size">{product.size}</span>}
        {product.out_of_stock && <span className="out-mark">Out of stock</span>}
      </Link>
      <CardAdd product={product} />
    </div>
  );
}

export function ProductGrid({ products }: { products: Product[] }) {
  return (
    <ul className="grid">
      {products.map((product) => (
        <li key={product.id}>
          <ProductCard product={product} />
        </li>
      ))}
    </ul>
  );
}

export function ProductRow({ products }: { products: Product[] }) {
  return (
    <ul className="row">
      {products.map((product) => (
        <li key={product.id}>
          <ProductCard product={product} />
        </li>
      ))}
    </ul>
  );
}
