import type { SyntheticEvent } from "react";
import { useState } from "react";

import { navigate } from "../router";

export function SearchBox({ storeName, typed = "" }: { storeName: string; typed?: string }) {
  const [text, setText] = useState(typed);
  const label = storeName === "" ? "Search" : `Search ${storeName}`;
  const submit = (event: SyntheticEvent) => {
    event.preventDefault();
    navigate(`/search?q=${encodeURIComponent(text.trim())}`);
  };
  return (
    <form className="search" role="search" onSubmit={submit}>
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <circle cx="10.5" cy="10.5" r="6.5" />
        <path d="M15.5 15.5 21 21" />
      </svg>
      <input
        type="search"
        enterKeyHint="search"
        aria-label={label}
        placeholder={label}
        value={text}
        onChange={(event) => {
          setText(event.target.value);
        }}
      />
    </form>
  );
}
