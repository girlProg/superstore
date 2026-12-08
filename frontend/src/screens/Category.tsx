import type { Category, Product, Store } from "../api/types";
import { useRead } from "../api/useRead";
import { SearchBand } from "../components/Band";
import { Notice } from "../components/Notice";
import { ProductGrid } from "../components/ProductCard";
import { productCount } from "../format";

function CategoryShelf({ id }: { id: string }) {
  const categories = useRead<Category[]>("/api/v1/categories/");
  const products = useRead<Product[]>(`/api/v1/products/?category=${encodeURIComponent(id)}`);
  const category =
    categories.state === "ready" ? categories.data.find((each) => each.id === id) : undefined;
  // Settled by the list of categories alone: the products of an address that is
  // no id are refused, which is not a connection fault.
  if (categories.state === "ready" && category === undefined) {
    return <p className="notice">This category is not on the shelf.</p>;
  }
  if (category === undefined || products.state !== "ready") {
    return <Notice answers={[categories, products]} kind="grid" />;
  }
  return (
    <>
      <h1>{category.name}</h1>
      <p className="count">{productCount(products.data.length)}</p>
      <ProductGrid products={products.data} />
    </>
  );
}

export function CategoryScreen({ store, id }: { store: Store; id: string }) {
  return (
    <>
      <SearchBand store={store} />
      <main>
        <CategoryShelf id={id} />
      </main>
    </>
  );
}
