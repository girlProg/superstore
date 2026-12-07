import { useEffect } from "react";

import type { Store } from "./api/types";
import { useRead } from "./api/useRead";
import { Notice } from "./components/Notice";
import { Dashboard } from "./dashboard/Dashboard";
import { useAddress } from "./router";
import { CategoryScreen } from "./screens/Category";
import { Home } from "./screens/Home";
import { ProductPage } from "./screens/ProductPage";
import { SearchScreen } from "./screens/Search";

interface Props {
  store: Store;
  onSaved: (store: Store) => void;
}

function Screen({ store, onSaved }: Props) {
  const address = useAddress();
  const [first = "", second = ""] = address.pathname.split("/").filter(Boolean);
  switch (first) {
    case "category":
      return <CategoryScreen key={second} store={store} id={second} />;
    case "search":
      return <SearchScreen store={store} typed={address.searchParams.get("q") ?? ""} />;
    case "product":
      return <ProductPage key={second} store={store} id={second} />;
    case "dashboard":
      return <Dashboard store={store} section={second} onSaved={onSaved} />;
    default:
      return <Home store={store} />;
  }
}

export function App() {
  const store = useRead<Store>("/api/v1/store/");
  const name = store.state === "ready" ? store.data.name : "";

  useEffect(() => {
    if (name !== "") document.title = name;
  }, [name]);

  // Every screen wears the store's name and colour, so none is drawn without them.
  if (store.state !== "ready") {
    return <Notice answers={[store]} />;
  }
  return <Screen store={store.data} onSaved={store.replace} />;
}
