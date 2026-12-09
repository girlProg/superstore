import { useRef, useState } from "react";

import type { Product, Store } from "../api/types";
import { useRead } from "../api/useRead";
import { addQuantity, useBasketItems } from "../basket/store";
import { Link } from "../components/Link";
import { Notice } from "../components/Notice";
import { ProductPrice } from "../components/Price";
import { ProductRow } from "../components/ProductCard";
import { goBack } from "../router";

// The dots below the photo track which one the customer has swiped to, and select one on tap.
function PhotoDots({
  count,
  shown,
  onSelect,
}: {
  count: number;
  shown: number;
  onSelect: (index: number) => void;
}) {
  if (count <= 1) return null;
  return (
    <div className="photo-dots" role="tablist" aria-label="Product photos">
      {Array.from({ length: count }, (_, index) => (
        <button
          key={index}
          type="button"
          role="tab"
          aria-selected={index === shown}
          aria-label={`Photo ${String(index + 1)} of ${String(count)}`}
          className={index === shown ? "photo-dot photo-dot-shown" : "photo-dot"}
          onClick={() => {
            onSelect(index);
          }}
        />
      ))}
    </div>
  );
}

const SWIPE_THRESHOLD = 24;

function ProductPhotos({ name, photos }: { name: string; photos: string[] }) {
  const [shown, setShown] = useState(0);
  const scroller = useRef<HTMLDivElement>(null);
  const dragStartX = useRef<number | null>(null);
  if (photos.length === 0) {
    return (
      <div className="product-photo">
        <span className="tile-name">{name}</span>
      </div>
    );
  }
  const goTo = (index: number) => {
    const node = scroller.current;
    if (node === null) return;
    const bounded = Math.max(0, Math.min(photos.length - 1, index));
    node.scrollTo({ left: bounded * node.clientWidth, behavior: "smooth" });
    setShown(bounded);
  };
  return (
    <div className="product-photo">
      <div
        className="photo-scroller"
        ref={scroller}
        onScroll={(event) => {
          const { scrollLeft, clientWidth } = event.currentTarget;
          setShown(Math.round(scrollLeft / clientWidth));
        }}
        onPointerDown={(event) => {
          dragStartX.current = event.clientX;
        }}
        onPointerUp={(event) => {
          const startX = dragStartX.current;
          dragStartX.current = null;
          if (startX === null) return;
          const moved = startX - event.clientX;
          if (moved > SWIPE_THRESHOLD) goTo(shown + 1);
          else if (moved < -SWIPE_THRESHOLD) goTo(shown - 1);
        }}
      >
        {photos.map((photo, index) => (
          <img key={photo} src={photo} alt={index === 0 ? name : ""} draggable={false} />
        ))}
      </div>
      <PhotoDots count={photos.length} shown={shown} onSelect={goTo} />
    </div>
  );
}

function ProductArticle({ product }: { product: Product }) {
  const { name, size, photos, out_of_stock: out } = product;
  return (
    <article className={out ? "product product-out" : "product"}>
      <ProductPhotos name={name} photos={photos} />
      <h1>{name}</h1>
      <p className="product-price">
        <ProductPrice product={product} />
      </p>
      {size !== "" && <p className="product-size">{size}</p>}
      {out && <p className="out-mark">Out of stock</p>}
    </article>
  );
}

// The floating basket button would cover the add bar here, so the page says itself
// what is already in the basket and links there.
function InBasket({ id }: { id: string }) {
  const held = useBasketItems()[id]?.quantity ?? 0;
  if (held === 0) return null;
  return (
    <p className="in-basket" role="status">
      {held} in your basket · <Link to="/basket">View basket</Link>
    </p>
  );
}

function AddToBasket({ product }: { product: Product }) {
  const [quantity, setQuantity] = useState(1);
  if (product.out_of_stock) return null;
  return (
    <div className="add-bar">
      <InBasket id={product.id} />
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
