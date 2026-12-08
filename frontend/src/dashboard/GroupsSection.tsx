import type { SyntheticEvent } from "react";
import { useState } from "react";

import { create, destroy, errorSentences, patch, RequestFailed } from "../api/client";
import type { Category, Group } from "../api/types";
import { useRead } from "../api/useRead";
import { Notice } from "../components/Notice";

interface Draft {
  name: string;
}

function draftOf(group: Group | null): Draft {
  return { name: group?.name ?? "" };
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

type Outcome = { state: "editing" | "saving" } | { state: "told"; words: string };

function GroupForm({
  categoryId,
  group,
  token,
  onSaved,
  onDeleted,
}: {
  categoryId: string;
  group: Group | null;
  token: string;
  onSaved: (group: Group) => void;
  onDeleted?: () => void;
}) {
  const [draft, setDraft] = useState(() => draftOf(group));
  const [outcome, setOutcome] = useState<Outcome>({ state: "editing" });

  const change = (part: Partial<Draft>) => {
    setDraft((current) => ({ ...current, ...part }));
    setOutcome({ state: "editing" });
  };

  const base = `/api/v1/categories/${categoryId}/groups/`;

  const submit = (event: SyntheticEvent) => {
    event.preventDefault();
    setOutcome({ state: "saving" });
    const address = group === null ? base : `${base}${group.id}/`;
    const write = group === null ? create<Group> : patch<Group>;
    write(address, token, { name: draft.name }).then(
      (saved) => {
        onSaved(saved);
        setDraft(draftOf(group === null ? null : saved));
        setOutcome({ state: "told", words: "Saved. The shop shows the change now." });
      },
      (error: unknown) => {
        setOutcome({ state: "told", words: whyNotSaved(error) });
      },
    );
  };

  const remove = () => {
    if (group === null || onDeleted === undefined) return;
    setOutcome({ state: "saving" });
    destroy(`${base}${group.id}/`, token).then(onDeleted, (error: unknown) => {
      setOutcome({ state: "told", words: whyNotSaved(error) });
    });
  };

  return (
    <form className="settings group-form" onSubmit={submit}>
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
      <p className="told" role="status">
        {outcome.state === "told" ? outcome.words : ""}
      </p>
      <div className="group-form-buttons">
        <button type="submit" className="main-button" disabled={outcome.state === "saving"}>
          {group === null ? "Add group" : "Save"}
        </button>
        {group !== null && (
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

function GroupsForCategory({ categoryId, token }: { categoryId: string; token: string }) {
  const groups = useRead<Group[]>(`/api/v1/categories/${categoryId}/groups/`);
  if (groups.state !== "ready") {
    return <Notice answers={[groups]} />;
  }
  const { data, replace } = groups;
  const save = (saved: Group) => {
    const without = data.filter((each) => each.id !== saved.id);
    replace([...without, saved].sort((left, right) => left.name.localeCompare(right.name)));
  };
  const remove = (id: string) => {
    replace(data.filter((each) => each.id !== id));
  };
  return (
    <>
      <ul className="group-forms">
        {data.map((group) => (
          <li key={group.id}>
            <GroupForm
              categoryId={categoryId}
              group={group}
              token={token}
              onSaved={save}
              onDeleted={() => {
                remove(group.id);
              }}
            />
          </li>
        ))}
      </ul>
      <h2>Add a group</h2>
      <GroupForm
        key={data.length}
        categoryId={categoryId}
        group={null}
        token={token}
        onSaved={save}
      />
    </>
  );
}

export function GroupsSection({ token }: { token: string }) {
  const categories = useRead<Category[]>("/api/v1/categories/");
  const [categoryId, setCategoryId] = useState<string | null>(null);
  if (categories.state !== "ready") {
    return <Notice answers={[categories]} />;
  }
  const { data } = categories;
  const chosen = categoryId ?? data[0]?.id ?? null;
  return (
    <>
      <h1>Groups</h1>
      <label className="group-category-picker">
        Category
        <select
          value={chosen ?? ""}
          onChange={(event) => {
            setCategoryId(event.target.value);
          }}
        >
          {data.map((category) => (
            <option key={category.id} value={category.id}>
              {category.name}
            </option>
          ))}
        </select>
      </label>
      {chosen !== null && <GroupsForCategory categoryId={chosen} token={token} />}
    </>
  );
}
