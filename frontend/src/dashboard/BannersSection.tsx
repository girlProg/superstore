import type { SyntheticEvent } from "react";
import { useState } from "react";

import { create, destroy, patch, RequestFailed } from "../api/client";
import type { Banner } from "../api/types";
import { useRead } from "../api/useRead";
import { Notice } from "../components/Notice";

interface Draft {
  words: string;
  starts: string;
  ends: string;
  position: string;
  pictureFile: File | null;
}

const BLANK: Pick<Banner, "words" | "starts" | "ends" | "position"> = {
  words: "",
  starts: "",
  ends: "",
  position: 0,
};

function draftOf(banner: Banner | null): Draft {
  const base = banner ?? BLANK;
  return {
    words: base.words,
    starts: base.starts,
    ends: base.ends,
    position: String(base.position),
    pictureFile: null,
  };
}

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

function formOf(draft: Draft): FormData {
  const form = new FormData();
  form.append("words", draft.words);
  form.append("starts", draft.starts);
  form.append("ends", draft.ends);
  form.append("position", draft.position);
  if (draft.pictureFile !== null) {
    form.append("picture", draft.pictureFile);
  }
  return form;
}

type Outcome = { state: "editing" | "saving" } | { state: "told"; words: string };

function BannerForm({
  banner,
  token,
  onSaved,
  onDeleted,
}: {
  banner: Banner | null;
  token: string;
  onSaved: (banner: Banner) => void;
  onDeleted?: () => void;
}) {
  const [draft, setDraft] = useState(() => draftOf(banner));
  const [outcome, setOutcome] = useState<Outcome>({ state: "editing" });
  const [saves, setSaves] = useState(0);

  const change = (part: Partial<Draft>) => {
    setDraft((current) => ({ ...current, ...part }));
    setOutcome({ state: "editing" });
  };

  const submit = (event: SyntheticEvent) => {
    event.preventDefault();
    if (banner === null && draft.pictureFile === null) {
      setOutcome({ state: "told", words: "Choose a picture." });
      return;
    }
    setOutcome({ state: "saving" });
    const address = banner === null ? "/api/v1/banners/" : `/api/v1/banners/${banner.id}/`;
    const write = banner === null ? create<Banner> : patch<Banner>;
    write(address, token, formOf(draft)).then(
      (saved) => {
        onSaved(saved);
        setDraft(draftOf(banner === null ? null : saved));
        setSaves((number) => number + 1);
        setOutcome({ state: "told", words: "Saved. The shop shows the change now." });
      },
      (error: unknown) => {
        setOutcome({ state: "told", words: whyNotSaved(error) });
      },
    );
  };

  const remove = () => {
    if (banner === null || onDeleted === undefined) return;
    setOutcome({ state: "saving" });
    destroy(`/api/v1/banners/${banner.id}/`, token).then(onDeleted, (error: unknown) => {
      setOutcome({ state: "told", words: whyNotSaved(error) });
    });
  };

  return (
    <form className="settings banner-form" onSubmit={submit}>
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
      {banner !== null && (
        <img src={banner.picture} alt="" className="banner-form-preview" loading="lazy" />
      )}
      <label>
        Words
        <input
          value={draft.words}
          maxLength={200}
          onChange={(event) => {
            change({ words: event.target.value });
          }}
        />
      </label>
      <label>
        Starts
        <input
          type="date"
          value={draft.starts}
          onChange={(event) => {
            change({ starts: event.target.value });
          }}
        />
      </label>
      <label>
        Ends
        <input
          type="date"
          value={draft.ends}
          onChange={(event) => {
            change({ ends: event.target.value });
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
      <div className="banner-form-buttons">
        <button type="submit" className="main-button" disabled={outcome.state === "saving"}>
          {banner === null ? "Add banner" : "Save"}
        </button>
        {banner !== null && (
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

export function BannersSection({ token }: { token: string }) {
  const banners = useRead<Banner[]>("/api/v1/banners/");
  if (banners.state !== "ready") {
    return <Notice answers={[banners]} />;
  }
  const { data, replace } = banners;
  const save = (saved: Banner) => {
    const without = data.filter((each) => each.id !== saved.id);
    replace([...without, saved].sort((left, right) => left.position - right.position));
  };
  const remove = (id: string) => {
    replace(data.filter((each) => each.id !== id));
  };
  return (
    <>
      <h1>Banners</h1>
      <ul className="banner-forms">
        {data.map((banner) => (
          <li key={banner.id}>
            <BannerForm
              banner={banner}
              token={token}
              onSaved={save}
              onDeleted={() => {
                remove(banner.id);
              }}
            />
          </li>
        ))}
      </ul>
      <h2>Add a banner</h2>
      <BannerForm key={data.length} banner={null} token={token} onSaved={save} />
    </>
  );
}
