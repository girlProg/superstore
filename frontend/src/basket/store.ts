// The basket itself: kept on the phone, in the browser, so it needs no sign-in and
// survives closing the app (FR-04). The server never sees it except to price it.
import { useSyncExternalStore } from "react";

import type { MissingItemChoice } from "../api/types";

export interface BasketLine {
  quantity: number;
  missing_item_choice: MissingItemChoice;
}

export type BasketItems = Record<string, BasketLine>;

const KEY = "superstore.basket";
const listeners = new Set<() => void>();

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isChoice(value: unknown): value is MissingItemChoice {
  return value === "swap" || value === "refund" || value === "ask";
}

function isLine(value: unknown): value is BasketLine {
  if (!isRecord(value)) return false;
  const { quantity, missing_item_choice: choice } = value;
  return typeof quantity === "number" && quantity >= 1 && isChoice(choice);
}

function readStored(): BasketItems {
  try {
    const raw = window.localStorage.getItem(KEY);
    if (raw === null) return {};
    const parsed: unknown = JSON.parse(raw);
    if (!isRecord(parsed)) return {};
    const items: BasketItems = {};
    for (const productId of Object.keys(parsed)) {
      const value = parsed[productId];
      if (isLine(value)) items[productId] = value;
    }
    return items;
  } catch {
    return {};
  }
}

let cached: BasketItems = readStored();

function write(items: BasketItems): void {
  cached = items;
  try {
    window.localStorage.setItem(KEY, JSON.stringify(items));
  } catch {
    // Storage may be unavailable (private browsing); the basket then lives only in memory.
  }
  for (const listener of listeners) listener();
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

function snapshot(): BasketItems {
  return cached;
}

export function useBasketItems(): BasketItems {
  return useSyncExternalStore(subscribe, snapshot);
}

export function basketCount(items: BasketItems): number {
  return Object.values(items).reduce((total, line) => total + line.quantity, 0);
}

/** Adds a product, or increases it, by `amount`. A new item defaults to swap. */
export function addQuantity(productId: string, amount: number): void {
  if (amount < 1) return;
  const existing = cached[productId];
  write({
    ...cached,
    [productId]: {
      quantity: (existing?.quantity ?? 0) + amount,
      missing_item_choice: existing?.missing_item_choice ?? "swap",
    },
  });
}

/** Decreases a product by one, removing it once it reaches zero. */
export function removeOne(productId: string): void {
  const existing = cached[productId];
  if (existing === undefined) return;
  if (existing.quantity <= 1) {
    removeItem(productId);
    return;
  }
  write({ ...cached, [productId]: { ...existing, quantity: existing.quantity - 1 } });
}

export function removeItem(productId: string): void {
  const rest: BasketItems = {};
  for (const [id, line] of Object.entries(cached)) {
    if (id !== productId) rest[id] = line;
  }
  write(rest);
}

export function setChoice(productId: string, choice: MissingItemChoice): void {
  const existing = cached[productId];
  if (existing === undefined) return;
  write({ ...cached, [productId]: { ...existing, missing_item_choice: choice } });
}

/** Empties the basket: everything it holds has become an order. */
export function clearBasket(): void {
  write({});
}

/** An alias kept for tests, which otherwise share this module's state across them. */
export function clearBasketForTests(): void {
  clearBasket();
}
