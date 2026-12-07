import { useSyncExternalStore } from "react";

function subscribe(changed: () => void): () => void {
  window.addEventListener("popstate", changed);
  return () => {
    window.removeEventListener("popstate", changed);
  };
}

export function useAddress(): URL {
  const href = useSyncExternalStore(subscribe, () => window.location.href);
  return new URL(href);
}

export function navigate(to: string): void {
  // The state marks an entry reached from inside the shop, so goBack stays inside it.
  window.history.pushState({ inShop: true }, "", to);
  window.scrollTo(0, 0);
  window.dispatchEvent(new PopStateEvent("popstate"));
}

export function goBack(): void {
  if (window.history.state === null) {
    navigate("/");
  } else {
    window.history.back();
  }
}
