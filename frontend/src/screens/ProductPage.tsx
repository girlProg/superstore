import { useState } from "react";

import type { Product, Store } from "../api/types";
import { useRead } from "../api/useRead";
import { addQuantity } from "../basket/store";
import { Notice } from "../components/Notice";
import { ProductPrice } from "../components/Price";
import { ProductRow } from "../components/ProductCard";
import { goBack } from "../router";

function ProductArticle({ product }: { product: Product }) {
  const { name, size, photo, out_of_stock: out } = product;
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
        <ProductPrice product={product} />
      </p>
      {size !== "" && <p className="product-size">{size}</p>}
      {out && <p className="out-mark">Out of stock</p>}
    </article>
  );
}

function AddToBasket({ product }: { product: Product }) {
  const [quantity, setQuantity] = useState(1);
  if (product.out_of_stock) return null;
  return (
    <div className="add-bar">
      <span className="stepper stepper-page">
        <button
          type="button"
          className="round step"
          aria-label="One fewer"
          disabled={quantity <= 1}
          onClick={() => {
            setQuantity((current) => Math.max(1, current - 1));
          }}
        >
          <span aria-hidden="true">−</span>
        </button>
        <span className="step-count" aria-label="Quantity">
          {quantity}
        </span>
        <button
          type="button"
          className="round step"
          aria-label="One more"
          onClick={() => {
            setQuantity((current) => current + 1);
          }}
        >
          <span aria-hidden="true">+</span>
        </button>
      </span>
      <button
        type="button"
        className="main-button add-to-basket"
        onClick={() => {
          addQuantity(product.id, quantity);
          setQuantity(1);
        }}
      >
        Add to basket
      </button>
    </div>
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

function Details({ id }: { id: string }) {
  const product = useRead<Product>(`/api/v1/products/${encodeURIComponent(id)}/`);
  if (product.state === "failed" && product.notFound) {
    return <p className="notice">This product is not on the shelf.</p>;
  }
  if (product.state !== "ready") {
    return <Notice answers={[product]} kind="product" />;
  }
  return (
    <>
      <ProductArticle product={product.data} />
      <SimilarProducts id={id} />
      <AddToBasket product={product.data} />
    </>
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
      </main>
    </>
  );
}
