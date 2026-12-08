import type { Banner, Category, Product, Store } from "../api/types";
import { useRead } from "../api/useRead";
import { Band, StoreMark } from "../components/Band";
import { Link } from "../components/Link";
import { Notice } from "../components/Notice";
import { ProductRow } from "../components/ProductCard";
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

function BannersRow() {
  const banners = useRead<Banner[]>("/api/v1/banners/");
  if (banners.state !== "ready" || banners.data.length === 0) {
    return null;
  }
  return (
    <ul className="banner-row" aria-label="Promotions">
      {banners.data.map((banner) => (
        <li key={banner.id} className="banner-card">
          <img src={banner.picture} alt={banner.words} />
          <p>{banner.words}</p>
        </li>
      ))}
    </ul>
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
      <ProductRow products={products} />
    </section>
  );
}

// FR-13: a category with a picture shows it round; staff set the categories' order,
// and the backend already lists them that way, so the shop reads them in order.
function CategoryIcon({ category }: { category: Category }) {
  if (category.photo === null) {
    return <Link to={`/category/${category.id}`}>{category.name}</Link>;
  }
  return (
    <Link to={`/category/${category.id}`} className="category-icon">
      <span className="category-icon-photo">
        <img src={category.photo} alt="" role="img" />
      </span>
      <span className="category-icon-name">{category.name}</span>
    </Link>
  );
}

function Shelf() {
  const categories = useRead<Category[]>("/api/v1/categories/");
  const products = useRead<Product[]>("/api/v1/products/");
  if (categories.state !== "ready" || products.state !== "ready") {
    return <Notice answers={[categories, products]} kind="home" />;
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
          <CategoryIcon key={category.id} category={category} />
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
        <BannersRow />
        <Shelf />
      </main>
    </>
  );
}
