import { useEffect, useState } from "react";

import { post } from "../api/client";
import type { Basket, BasketItemInput } from "../api/types";
import type { BasketItems } from "./store";

export type PricingAnswer =
  { state: "loading" } | { state: "failed" } | { state: "ready"; data: Basket };

interface Settled {
  items: BasketItems;
  answer: PricingAnswer;
}

/** The shape both the basket and checkout send for an item: used by both. */
export function toRequestItems(items: BasketItems): BasketItemInput[] {
  return Object.entries(items).map(([product, line]) => ({
    product,
    quantity: line.quantity,
    missing_item_choice: line.missing_item_choice,
  }));
}

/** Prices the basket the phone holds, from the shelf, on every change to it. */
export function useBasketPricing(items: BasketItems): PricingAnswer {
  const [settled, setSettled] = useState<Settled>(() => ({
    items,
    answer: { state: "loading" },
  }));

  useEffect(() => {
    let wanted = true;
    post<Basket>("/api/v1/basket/", { items: toRequestItems(items) }).then(
      (data) => {
        if (wanted) setSettled({ items, answer: { state: "ready", data } });
      },
      () => {
        if (wanted) setSettled({ items, answer: { state: "failed" } });
      },
    );
    return () => {
      wanted = false;
    };
  }, [items]);

  // A fetch for a newer `items` is still in flight until it settles, in its own render.
  return settled.items === items ? settled.answer : { state: "loading" };
}
