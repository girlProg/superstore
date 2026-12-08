import type { SyntheticEvent } from "react";
import { useState } from "react";

import { create, destroy, errorSentences, patch, RequestFailed } from "../api/client";
import type { Category } from "../api/types";
import { useRead } from "../api/useRead";
import { Notice } from "../components/Notice";

interface Draft {
  name: string;
  position: string;
  pictureFile: File | null;
}

function draftOf(category: Category | null): Draft {
  return {
    name: category?.name ?? "",
    position: String(category?.position ?? 0),
    pictureFile: null,
  };
}

function whyNotSaved(error: unknown): string {
  if (!(error instanceof RequestFailed)) {
    return error instanceof Error ? error.message : "The change was not saved.";
  }
  if (error.status === 401 || error.status === 403) {
    return "Your sign-in has ended. Reload this page to sign in again.";
  }
  const reasons = error.status === 400 ? errorSentences(error.body).join(" ") : "";
  return `The change was not saved. ${reasons}`.trim();
}

function formOf(draft: Draft): FormData {
  const form = new FormData();
  form.append("name", draft.name);
  form.append("position", draft.position);
  if (draft.pictureFile !== null) {
    form.append("photo", draft.pictureFile);
  }
  return form;
}

type Outcome = { state: "editing" | "saving" } | { state: "told"; words: string };

function CategoryForm({
  category,
  token,
  onSaved,
  onDeleted,
}: {
  category: Category | null;
  token: string;
  onSaved: (category: Category) => void;
  onDeleted?: () => void;
}) {
  const [draft, setDraft] = useState(() => draftOf(category));
  const [outcome, setOutcome] = useState<Outcome>({ state: "editing" });
  const [saves, setSaves] = useState(0);

  const change = (part: Partial<Draft>) => {
    setDraft((current) => ({ ...current, ...part }));
    setOutcome({ state: "editing" });
  };

  const submit = (event: SyntheticEvent) => {
    event.preventDefault();
    setOutcome({ state: "saving" });
    const address =
      category === null ? "/api/v1/categories/" : `/api/v1/categories/${category.id}/`;
    const write = category === null ? create<Category> : patch<Category>;
    write(address, token, formOf(draft)).then(
      (saved) => {
        onSaved(saved);
        setDraft(draftOf(category === null ? null : saved));
        setSaves((number) => number + 1);
        setOutcome({ state: "told", words: "Saved. The shop shows the change now." });
      },
      (error: unknown) => {
        setOutcome({ state: "told", words: whyNotSaved(error) });
      },
    );
  };

  const remove = () => {
    if (category === null || onDeleted === undefined) return;
    setOutcome({ state: "saving" });
    destroy(`/api/v1/categories/${category.id}/`, token).then(onDeleted, (error: unknown) => {
      setOutcome({ state: "told", words: whyNotSaved(error) });
    });
  };

  return (
    <form className="settings category-form" onSubmit={submit}>
      <label>
        Picture
        <input
          key={saves}
          type="file"
          accept="image/*"
          onChange={(event) => {
            change({ pictureFile: event.target.files?.[0] ?? null });
          }}
        />
      </label>
      {category?.photo !== null && category?.photo !== undefined && (
        <img src={category.photo} alt="" className="category-form-preview" loading="lazy" />
      )}
      <label>
        Name
        <input
          value={draft.name}
          maxLength={100}
          onChange={(event) => {
            change({ name: event.target.value });
          }}
        />
      </label>
      <label>
        Position
        <input
          type="number"
          inputMode="numeric"
          min={0}
          step={1}
          value={draft.position}
          onChange={(event) => {
            change({ position: event.target.value });
          }}
        />
      </label>
      <p className="told" role="status">
        {outcome.state === "told" ? outcome.words : ""}
      </p>
      <div className="category-form-buttons">
        <button type="submit" className="main-button" disabled={outcome.state === "saving"}>
          {category === null ? "Add category" : "Save"}
        </button>
        {category !== null && (
          <button
            type="button"
            className="danger-button"
            disabled={outcome.state === "saving"}
            onClick={remove}
          >
            Delete
          </button>
        )}
      </div>
    </form>
  );
}

export function CategoriesSection({ token }: { token: string }) {
  const categories = useRead<Category[]>("/api/v1/categories/");
  if (categories.state !== "ready") {
    return <Notice answers={[categories]} />;
  }
  const { data, replace } = categories;
  const save = (saved: Category) => {
    const without = data.filter((each) => each.id !== saved.id);
    replace(
      [...without, saved].sort((left, right) => (left.position ?? 0) - (right.position ?? 0)),
    );
  };
  const remove = (id: string) => {
    replace(data.filter((each) => each.id !== id));
  };
  return (
    <>
      <h1>Categories</h1>
      <ul className="category-forms">
        {data.map((category) => (
          <li key={category.id}>
            <CategoryForm
              category={category}
              token={token}
              onSaved={save}
              onDeleted={() => {
                remove(category.id);
              }}
            />
          </li>
        ))}
      </ul>
      <h2>Add a category</h2>
      <CategoryForm key={data.length} category={null} token={token} onSaved={save} />
    </>
  );
}
