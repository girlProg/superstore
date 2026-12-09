import { useEffect } from "react";

import type { Store } from "./api/types";
import { useRead } from "./api/useRead";
import { useBasketItems } from "./basket/store";
import { BasketBar } from "./components/BasketBar";
import { Notice } from "./components/Notice";
import { Dashboard } from "./dashboard/Dashboard";
import { useAddress } from "./router";
import { BasketScreen } from "./screens/Basket";
import { CategoryScreen } from "./screens/Category";
import { CheckoutScreen } from "./screens/Checkout";
import { Home } from "./screens/Home";
import { OrderScreen } from "./screens/Order";
import { ProductPage } from "./screens/ProductPage";
import { SearchScreen } from "./screens/Search";
import { SignInScreen } from "./screens/SignIn";

interface Props {
  store: Store;
  onSaved: (store: Store) => void;
}

function CatalogScreen({ store, first, second }: { store: Store; first: string; second: string }) {
  const address = useAddress();
  switch (first) {
    case "category":
      return <CategoryScreen key={second} store={store} id={second} />;
    case "search":
      return <SearchScreen store={store} typed={address.searchParams.get("q") ?? ""} />;
    case "product":
      return <ProductPage key={second} store={store} id={second} />;
    default:
      return <Home store={store} />;
  }
}

function ShopScreen({ store, first, second }: { store: Store; first: string; second: string }) {
  switch (first) {
    case "basket":
      return <BasketScreen store={store} />;
    case "sign-in":
      return <SignInScreen />;
    case "checkout":
      return <CheckoutScreen store={store} />;
    case "orders":
      return <OrderScreen store={store} id={second} />;
    default:
      return <CatalogScreen store={store} first={first} second={second} />;
  }
}

function Screen({ store, onSaved }: Props) {
  const address = useAddress();
  const [first = "", second = ""] = address.pathname.split("/").filter(Boolean);
  if (first === "dashboard") {
    return <Dashboard store={store} section={second} onSaved={onSaved} />;
  }
  return <ShopScreen store={store} first={first} second={second} />;
}

// Screens with their own full-page layout, or (product) their own add bar at the
// bottom, draw no basket bar over it.
const HIDDEN_BASKET_BAR_SCREENS = new Set([
  "dashboard",
  "basket",
  "sign-in",
  "checkout",
  "orders",
  "product",
]);

function showsBasketBar(first: string): boolean {
  return !HIDDEN_BASKET_BAR_SCREENS.has(first);
}

export function App() {
  const store = useRead<Store>("/api/v1/store/");
  const name = store.state === "ready" ? store.data.name : "";
  const basketItems = useBasketItems();
  const address = useAddress();
  const [first = ""] = address.pathname.split("/").filter(Boolean);

  useEffect(() => {
    if (name !== "") document.title = name;
  }, [name]);

  // Every screen wears the store's name and colour, so none is drawn without them.
  if (store.state !== "ready") {
    return <Notice answers={[store]} />;
  }
  return (
    <>
      <Screen store={store.data} onSaved={store.replace} />
      {showsBasketBar(first) && <BasketBar items={basketItems} />}
    </>
  );
}
