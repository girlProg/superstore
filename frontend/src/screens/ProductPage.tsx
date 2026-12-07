import type { Product, Store } from "../api/types";
import { useRead } from "../api/useRead";
import { Notice } from "../components/Notice";
import { Price } from "../components/Price";
import { ProductRow } from "../components/ProductCard";
import { goBack } from "../router";

function Details({ id }: { id: string }) {
  const product = useRead<Product>(`/api/v1/products/${encodeURIComponent(id)}/`);
  if (product.state === "failed" && product.notFound) {
    return <p className="notice">This product is not on the shelf.</p>;
  }
  if (product.state !== "ready") {
    return <Notice answers={[product]} />;
  }
  const { name, size, price, photo, out_of_stock: out } = product.data;
  return (
    <article className={out ? "product product-out" : "product"}>
      <div className="product-photo">
        {photo === null ? (
          <span className="tile-name">{name}</span>
        ) : (
          <img src={photo} alt={name} />
        )}
      </div>
      <h1>{name}</h1>
      <p className="product-price">
        <Price price={price} />
      </p>
      {size !== "" && <p className="product-size">{size}</p>}
      {out && <p className="out-mark">Out of stock</p>}
    </article>
  );
}

// The page serves without them, so their loading and failure stay silent.
function SimilarProducts({ id }: { id: string }) {
  const similar = useRead<Product[]>(`/api/v1/products/${encodeURIComponent(id)}/similar/`);
  if (similar.state !== "ready" || similar.data.length === 0) {
    return null;
  }
  return (
    <section className="similar" aria-labelledby="similar">
      <div className="row-head">
        <h2 id="similar">Similar products</h2>
      </div>
      <ProductRow products={similar.data} />
    </section>
  );
}

export function ProductPage({ store, id }: { store: Store; id: string }) {
  return (
    <>
      <div className={`behind band-${store.look.header}`} />
      <main className="sheet product-sheet">
        <button type="button" className="close" aria-label="Close" onClick={goBack}>
          <span aria-hidden="true">✕</span>
        </button>
        <Details id={id} />
        <SimilarProducts id={id} />
      </main>
    </>
  );
}
