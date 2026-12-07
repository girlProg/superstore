import type { ReactNode } from "react";

import type { Store } from "../api/types";
import { goBack } from "../router";
import { SearchBox } from "./SearchBox";

export function Band({
  store,
  className = "",
  children,
}: {
  store: Store;
  className?: string;
  children: ReactNode;
}) {
  return <header className={`band band-${store.look.header} ${className}`}>{children}</header>;
}

export function StoreMark({ store }: { store: Store }) {
  if (store.logo === null) return null;
  return <img className="logo" src={store.logo} alt={store.name} />;
}

// The narrow header of the screens below home: a way back and the search box.
export function SearchBand({ store, typed }: { store: Store; typed?: string }) {
  return (
    <Band store={store} className="band-slim">
      <button type="button" className="round" aria-label="Back" onClick={goBack}>
        <span aria-hidden="true">←</span>
      </button>
      <SearchBox key={typed} storeName={store.name} {...(typed === undefined ? {} : { typed })} />
    </Band>
  );
}
