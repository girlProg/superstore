import type { Category, Product, Store } from "../api/types";
import { useRead } from "../api/useRead";
import { SearchBand } from "../components/Band";
import { Notice } from "../components/Notice";
import { ProductGrid } from "../components/ProductCard";
import { productCount } from "../format";

function CategoryShelf({ id }: { id: string }) {
  const categories = useRead<Category[]>("/api/v1/categories/");
  const products = useRead<Product[]>(`/api/v1/products/?category=${encodeURIComponent(id)}`);
  if (categories.state !== "ready" || products.state !== "ready") {
    return <Notice answers={[categories, products]} />;
  }
  const category = categories.data.find((each) => each.id === id);
  if (category === undefined) {
    return <p className="notice">This category is not on the shelf.</p>;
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
