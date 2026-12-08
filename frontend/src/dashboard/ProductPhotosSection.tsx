import { useState } from "react";

import { create, destroy, patch, RequestFailed } from "../api/client";
import type { Product, ProductPhoto } from "../api/types";
import { useRead } from "../api/useRead";
import { Notice } from "../components/Notice";

// Matches MAX_EXTRA_PHOTOS in the backend's catalog models (FR-17).
const MAX_EXTRA_PHOTOS = 7;

function sentences(body: unknown): string[] {
  if (typeof body === "string") return [body];
  if (typeof body !== "object" || body === null) return [];
  return Object.values(body).flatMap(sentences);
}

function whyNotSaved(error: unknown): string {
  if (!(error instanceof RequestFailed)) {
    return error instanceof Error ? error.message : "The change was not saved.";
  }
  if (error.status === 401 || error.status === 403) {
    return "Your sign-in has ended. Reload this page to sign in again.";
  }
  const reasons = error.status === 400 ? sentences(error.body).join(" ") : "";
  return `The change was not saved. ${reasons}`.trim();
}

function ProductPicker({ onPick }: { onPick: (product: Product) => void }) {
  const [text, setText] = useState("");
  const results = useRead<Product[]>(`/api/v1/products/?search=${encodeURIComponent(text)}`);
  const matches = text.trim() !== "" && results.state === "ready" ? results.data : [];
  return (
    <div className="photo-picker">
      <label>
        Find a product
        <input
          value={text}
          placeholder="Product name"
          onChange={(event) => {
            setText(event.target.value);
          }}
        />
      </label>
      {matches.length > 0 && (
        <ul className="photo-picker-results">
          {matches.map((product) => (
            <li key={product.id}>
              <button
                type="button"
                onClick={() => {
                  onPick(product);
                  setText("");
                }}
              >
                {product.name}
                {product.size !== "" && ` (${product.size})`}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function PhotosForm({ product, token }: { product: Product; token: string }) {
  const photos = useRead<ProductPhoto[]>(`/api/v1/products/${product.id}/photos/`);
  const [told, setTold] = useState("");
  const [busy, setBusy] = useState(false);
  const [adds, setAdds] = useState(0);

  if (photos.state !== "ready") {
    return <Notice answers={[photos]} />;
  }
  const { data, replace } = photos;
  const sorted = [...data].sort((left, right) => left.position - right.position);
  const base = `/api/v1/products/${product.id}/photos/`;

  const addPhoto = (file: File) => {
    setBusy(true);
    setTold("");
    const form = new FormData();
    form.append("photo", file);
    create<ProductPhoto>(base, token, form).then(
      (saved) => {
        replace([...data, saved]);
        setAdds((number) => number + 1);
        setBusy(false);
      },
      (error: unknown) => {
        setTold(whyNotSaved(error));
        setBusy(false);
      },
    );
  };

  const removePhoto = (photo: ProductPhoto) => {
    setBusy(true);
    setTold("");
    destroy(`${base}${photo.id}/`, token).then(
      () => {
        const without = data
          .filter((each) => each.id !== photo.id)
          .map((each) =>
            each.position > photo.position ? { ...each, position: each.position - 1 } : each,
          );
        replace(without);
        setBusy(false);
      },
      (error: unknown) => {
        setTold(whyNotSaved(error));
        setBusy(false);
      },
    );
  };

  const move = (photo: ProductPhoto, direction: "up" | "down") => {
    setBusy(true);
    setTold("");
    patch<ProductPhoto[]>(`${base}${photo.id}/move/`, token, { direction }).then(
      (updated) => {
        replace([...updated].sort((left, right) => left.position - right.position));
        setBusy(false);
      },
      (error: unknown) => {
        setTold(whyNotSaved(error));
        setBusy(false);
      },
    );
  };

  return (
    <form
      className="settings photo-form"
      onSubmit={(event) => {
        event.preventDefault();
      }}
    >
      <h2>
        {product.name}
        {product.size !== "" && ` (${product.size})`}
      </h2>
      <div className="photo-form-main">
        {product.photo !== null ? (
          <img src={product.photo} alt="" className="photo-form-preview" loading="lazy" />
        ) : (
          <span className="photo-form-blank">No main photo</span>
        )}
        <p className="hint">Main photo, shown first on the shelf</p>
      </div>
      <ul className="photo-form-extras">
        {sorted.map((photo, index) => (
          <li key={photo.id} className="photo-form-extra">
            <img src={photo.photo} alt="" className="photo-form-preview" loading="lazy" />
            <div className="photo-form-extra-buttons">
              <button
                type="button"
                className="photo-form-move"
                aria-label="Move earlier"
                disabled={busy || index === 0}
                onClick={() => {
                  move(photo, "up");
                }}
              >
                <span aria-hidden="true">↑</span>
              </button>
              <button
                type="button"
                className="photo-form-move"
                aria-label="Move later"
                disabled={busy || index === sorted.length - 1}
                onClick={() => {
                  move(photo, "down");
                }}
              >
                <span aria-hidden="true">↓</span>
              </button>
              <button
                type="button"
                className="danger-button"
                disabled={busy}
                onClick={() => {
                  removePhoto(photo);
                }}
              >
                Delete
              </button>
            </div>
          </li>
        ))}
      </ul>
      <label>
        Add a photo
        <input
          key={adds}
          type="file"
          accept="image/*"
          disabled={busy || sorted.length >= MAX_EXTRA_PHOTOS}
          onChange={(event) => {
            const file = event.target.files?.[0];
            if (file !== undefined) addPhoto(file);
          }}
        />
      </label>
      {sorted.length >= MAX_EXTRA_PHOTOS && (
        <p className="hint">A product may have at most {MAX_EXTRA_PHOTOS} extra photos.</p>
      )}
      <p className="told" role="status">
        {told}
      </p>
    </form>
  );
}

export function ProductPhotosSection({ token }: { token: string }) {
  const [product, setProduct] = useState<Product | null>(null);
  return (
    <>
      <h1>Product photos</h1>
      <ProductPicker onPick={setProduct} />
      {product !== null && <PhotosForm key={product.id} product={product} token={token} />}
    </>
  );
}
