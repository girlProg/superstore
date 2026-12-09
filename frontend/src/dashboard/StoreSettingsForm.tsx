import type { SyntheticEvent } from "react";
import { useState } from "react";

import type { HeaderColour, Store } from "../api/types";
import { BankFields } from "./BankFields";
import { draftOf, save, SIMILAR_PRODUCTS_MOST, whyNotSaved, type Draft } from "./changes";
import { HoursFields } from "./HoursFields";
import { LogoFields } from "./LogoFields";

const COLOURS: readonly [HeaderColour, string][] = [
  ["red", "Red"],
  ["green", "Green"],
  ["white", "White"],
];

interface Props {
  store: Store;
  token: string;
  onSaved: (store: Store) => void;
}
type Outcome = { state: "editing" | "saving" } | { state: "told"; words: string };

function useStoreDraft({ store, token, onSaved }: Props) {
  const [draft, setDraft] = useState(() => draftOf(store));
  const [outcome, setOutcome] = useState<Outcome>({ state: "editing" });
  // A file input cannot be emptied through its value, so a new one replaces it.
  const [saves, setSaves] = useState(0);

  const change = (part: Partial<Draft>) => {
    setDraft((current) => ({ ...current, ...part }));
    setOutcome({ state: "editing" });
  };
  const submit = (event: SyntheticEvent) => {
    event.preventDefault();
    setOutcome({ state: "saving" });
    save(draft, token).then(
      (saved) => {
        onSaved(saved);
        setDraft(draftOf(saved));
        setSaves((number) => number + 1);
        setOutcome({ state: "told", words: "Saved. The shop shows the change now." });
      },
      (error: unknown) => {
        setOutcome({ state: "told", words: whyNotSaved(error) });
      },
    );
  };
  return { draft, outcome, saves, change, submit };
}

export function StoreSettingsForm(props: Props) {
  const { draft, outcome, saves, change, submit } = useStoreDraft(props);
  return (
    <form className="settings" onSubmit={submit}>
      <h1>Store settings</h1>
      <label>
        Store name
        <input
          value={draft.name}
          maxLength={100}
          onChange={(event) => {
            change({ name: event.target.value });
          }}
        />
      </label>
      <label>
        Address
        <input
          value={draft.address}
          maxLength={255}
          onChange={(event) => {
            change({ address: event.target.value });
          }}
        />
      </label>
      <LogoFields key={saves} logo={props.store.logo} draft={draft} onChange={change} />
      <label>
        Header colour
        <select
          value={draft.header}
          onChange={(event) => {
            const chosen = COLOURS.find(([value]) => value === event.target.value);
            if (chosen) change({ header: chosen[0] });
          }}
        >
          {COLOURS.map(([value, words]) => (
            <option key={value} value={value}>
              {words}
            </option>
          ))}
        </select>
      </label>
      <HoursFields
        hours={draft.hours}
        onChange={(hours) => {
          change({ hours });
        }}
      />
      <div className="field">
        <label>
          Similar products
          <input
            type="number"
            inputMode="numeric"
            min={1}
            max={SIMILAR_PRODUCTS_MOST}
            step={1}
            value={draft.similarProducts}
            aria-describedby="similar-products-hint"
            onChange={(event) => {
              change({ similarProducts: event.target.value });
            }}
          />
        </label>
        <p id="similar-products-hint" className="hint">
          How many products from the same category a product page shows.
        </p>
      </div>
      <BankFields
        bank={draft.bank}
        onChange={(bank) => {
          change({ bank });
        }}
      />
      <p className="told" role="status">
        {outcome.state === "told" ? outcome.words : ""}
      </p>
      <button type="submit" className="main-button" disabled={outcome.state === "saving"}>
        Save
      </button>
    </form>
  );
}
