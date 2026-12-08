import type { Category, Group, Product, Store } from "../api/types";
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

// FR-18: a group inside the category shows its own products in its own row.
function GroupBox({ group, products }: { group: Group; products: Product[] }) {
  const heading = `group-${group.id}`;
  return (
    <li className="group-box" aria-labelledby={heading}>
      <h3 id={heading}>{group.name}</h3>
      <ProductRow products={products} />
    </li>
  );
}

function CategoryRow({
  category,
  products,
  groups,
}: {
  category: Category;
  products: Product[];
  groups: { group: Group; products: Product[] }[];
}) {
  const heading = `row-${category.id}`;
  const ungrouped = products.filter((product) => product.group === null);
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
      {ungrouped.length > 0 && <ProductRow products={ungrouped} />}
      {groups.length > 0 && (
        <ul className="group-row">
          {groups.map(({ group, products: inGroup }) => (
            <GroupBox key={group.id} group={group} products={inGroup} />
          ))}
        </ul>
      )}
    </section>
  );
}

function Shelf() {
  const categories = useRead<Category[]>("/api/v1/categories/");
  const groups = useRead<Group[]>("/api/v1/groups/");
  const products = useRead<Product[]>("/api/v1/products/");
  if (categories.state !== "ready" || groups.state !== "ready" || products.state !== "ready") {
    return <Notice answers={[categories, groups, products]} kind="home" />;
  }
  if (products.data.length === 0) {
    return <p className="notice">There are no products on the shelf yet.</p>;
  }
  const rows = categories.data
    .map((category) => {
      const inCategory = products.data.filter((product) => product.category === category.id);
      const categoryGroups = groups.data
        .filter((group) => group.category === category.id)
        .map((group) => ({
          group,
          products: inCategory.filter((product) => product.group === group.id),
        }))
        .filter((row) => row.products.length > 0);
      return { category, products: inCategory, groups: categoryGroups };
    })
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
