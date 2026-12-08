import type { Product, Store } from "../api/types";
import { useRead } from "../api/useRead";
import { SearchBand } from "../components/Band";
import { Notice } from "../components/Notice";
import { ProductGrid } from "../components/ProductCard";
import { productCount } from "../format";

function Results({ typed }: { typed: string }) {
  const products = useRead<Product[]>(`/api/v1/products/?search=${encodeURIComponent(typed)}`);
  if (products.state !== "ready") {
    return <Notice answers={[products]} kind="grid" />;
  }
  if (products.data.length === 0) {
    return (
      <p className="notice">
        Nothing on the shelf matches “{typed}”. Try a shorter part of the name.
      </p>
    );
  }
  return (
    <>
      <p className="count">{productCount(products.data.length)}</p>
      <ProductGrid products={products.data} />
    </>
  );
}

export function SearchScreen({ store, typed }: { store: Store; typed: string }) {
  return (
    <>
      <SearchBand store={store} typed={typed} />
      <main>
        <h1 className="unseen">Search results</h1>
        {typed === "" ? (
          <p className="notice">Type part of a product’s name.</p>
        ) : (
          <Results typed={typed} />
        )}
      </main>
    </>
  );
}
