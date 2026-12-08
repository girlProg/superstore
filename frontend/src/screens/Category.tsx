import type { Category, Group, Product, Store } from "../api/types";
import { useRead } from "../api/useRead";
import { SearchBand } from "../components/Band";
import { Notice } from "../components/Notice";
import { ProductGrid, ProductRow } from "../components/ProductCard";
import { productCount } from "../format";

// FR-18: a group inside the category shows its own products in its own row.
function GroupRow({ group, products }: { group: Group; products: Product[] }) {
  const heading = `group-${group.id}`;
  return (
    <section aria-labelledby={heading}>
      <div className="row-head">
        <h2 id={heading}>{group.name}</h2>
      </div>
      <ProductRow products={products} />
    </section>
  );
}

function CategoryShelf({ id }: { id: string }) {
  const categories = useRead<Category[]>("/api/v1/categories/");
  const groups = useRead<Group[]>(`/api/v1/categories/${encodeURIComponent(id)}/groups/`);
  const products = useRead<Product[]>(`/api/v1/products/?category=${encodeURIComponent(id)}`);
  const category =
    categories.state === "ready" ? categories.data.find((each) => each.id === id) : undefined;
  // Settled by the list of categories alone: the products of an address that is
  // no id are refused, which is not a connection fault.
  if (categories.state === "ready" && category === undefined) {
    return <p className="notice">This category is not on the shelf.</p>;
  }
  if (category === undefined || groups.state !== "ready" || products.state !== "ready") {
    return <Notice answers={[categories, groups, products]} kind="grid" />;
  }
  const groupRows = groups.data
    .map((group) => ({
      group,
      products: products.data.filter((product) => product.group === group.id),
    }))
    .filter((row) => row.products.length > 0);
  const ungrouped = products.data.filter((product) => product.group === null);
  return (
    <>
      <h1>{category.name}</h1>
      <p className="count">{productCount(products.data.length)}</p>
      {groupRows.map((row) => (
        <GroupRow key={row.group.id} group={row.group} products={row.products} />
      ))}
      {ungrouped.length > 0 && <ProductGrid products={ungrouped} />}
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
