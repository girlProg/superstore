import type { Product } from "../api/types";
import { Link } from "./Link";
import { Price } from "./Price";

export function ProductCard({ product }: { product: Product }) {
  return (
    <Link className={product.out_of_stock ? "card card-out" : "card"} to={`/product/${product.id}`}>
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
