import type { Category, Product, Store } from "../api/types";
import { useRead } from "../api/useRead";
import { Band, StoreMark } from "../components/Band";
import { Link } from "../components/Link";
import { Notice } from "../components/Notice";
import { ProductCard } from "../components/ProductCard";
import { SearchBox } from "../components/SearchBox";
import { todaysHours } from "../format";

function HomeBand({ store }: { store: Store }) {
  return (
    <Band store={store} className="band-home">
      <div className="store">
        <StoreMark store={store} />
        <div className="store-words">
          <p className="store-name">{store.name}</p>
          {store.address !== "" && <p>{store.address}</p>}
          {store.opening_hours !== null && <p>{todaysHours(store.opening_hours, new Date())}</p>}
        </div>
      </div>
      <SearchBox storeName={store.name} />
    </Band>
  );
}

function CategoryRow({ category, products }: { category: Category; products: Product[] }) {
  const heading = `row-${category.id}`;
  return (
    <section aria-labelledby={heading}>
      <div className="row-head">
        <h2 id={heading}>{category.name}</h2>
        <Link
          className="arrow"
          to={`/category/${category.id}`}
          aria-label={`See all ${category.name}`}
        >
          <span aria-hidden="true">→</span>
        </Link>
      </div>
      <ul className="row">
        {products.map((product) => (
          <li key={product.id}>
            <ProductCard product={product} />
          </li>
        ))}
      </ul>
    </section>
  );
}

function Shelf() {
  const categories = useRead<Category[]>("/api/v1/categories/");
  const products = useRead<Product[]>("/api/v1/products/");
  if (categories.state !== "ready" || products.state !== "ready") {
    return <Notice answers={[categories, products]} />;
  }
  if (products.data.length === 0) {
    return <p className="notice">There are no products on the shelf yet.</p>;
  }
  const rows = categories.data
    .map((category) => ({
      category,
      products: products.data.filter((product) => product.category === category.id),
    }))
    .filter((row) => row.products.length > 0);
  return (
    <>
      <nav className="chips" aria-label="Categories">
        {rows.map(({ category }) => (
          <Link key={category.id} to={`/category/${category.id}`}>
            {category.name}
          </Link>
        ))}
      </nav>
      {rows.map((row) => (
        <CategoryRow key={row.category.id} {...row} />
      ))}
    </>
  );
}

export function Home({ store }: { store: Store }) {
  return (
    <>
      <HomeBand store={store} />
      <main className="sheet">
        <Shelf />
      </main>
    </>
  );
}
