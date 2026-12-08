import { act, renderHook } from "@testing-library/react";

import {
  addQuantity,
  basketCount,
  clearBasketForTests,
  removeItem,
  removeOne,
  setChoice,
  useBasketItems,
} from "./store";

const PUFFS = "0199b000-0000-7000-8000-000000000002";
const CHIN_CHIN = "0199b000-0000-7000-8000-000000000003";

afterEach(() => {
  clearBasketForTests();
});

test("adding a product starts it at that quantity with the default choice", () => {
  addQuantity(PUFFS, 1);

  const { result } = renderHook(() => useBasketItems());

  expect(result.current[PUFFS]).toEqual({ quantity: 1, missing_item_choice: "swap" });
});

test("adding again increases the quantity instead of replacing the item", () => {
  addQuantity(PUFFS, 1);
  addQuantity(PUFFS, 2);

  const { result } = renderHook(() => useBasketItems());

  expect(result.current[PUFFS]?.quantity).toBe(3);
});

test("an amount of zero or less changes nothing", () => {
  addQuantity(PUFFS, 0);
  addQuantity(PUFFS, -1);

  const { result } = renderHook(() => useBasketItems());

  expect(result.current[PUFFS]).toBeUndefined();
});

test("removing one keeps the chosen replacement until the quantity reaches zero", () => {
  addQuantity(PUFFS, 2);
  setChoice(PUFFS, "ask");

  removeOne(PUFFS);
  const { result } = renderHook(() => useBasketItems());
  expect(result.current[PUFFS]).toEqual({ quantity: 1, missing_item_choice: "ask" });

  act(() => {
    removeOne(PUFFS);
  });
  expect(result.current[PUFFS]).toBeUndefined();
});

test("removing one that was never added does nothing", () => {
  removeOne(PUFFS);

  const { result } = renderHook(() => useBasketItems());

  expect(result.current[PUFFS]).toBeUndefined();
});

test("removeItem takes the item out whatever its quantity", () => {
  addQuantity(PUFFS, 4);

  removeItem(PUFFS);

  const { result } = renderHook(() => useBasketItems());
  expect(result.current[PUFFS]).toBeUndefined();
});

test("setChoice only changes an item that is in the basket", () => {
  setChoice(PUFFS, "refund");

  const { result } = renderHook(() => useBasketItems());

  expect(result.current[PUFFS]).toBeUndefined();
});

test("basketCount totals the quantity of every line", () => {
  addQuantity(PUFFS, 2);
  addQuantity(CHIN_CHIN, 3);

  const { result } = renderHook(() => useBasketItems());

  expect(basketCount(result.current)).toBe(5);
});

test("the basket still works in memory when storage refuses to save it", () => {
  const blocked = vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
    throw new DOMException("storage is full");
  });

  addQuantity(PUFFS, 1);
  const { result } = renderHook(() => useBasketItems());

  expect(result.current[PUFFS]?.quantity).toBe(1);
  blocked.mockRestore();
});

test("the basket survives being read again, as it would after closing the app", () => {
  addQuantity(PUFFS, 2);
  setChoice(PUFFS, "refund");

  const stored: unknown = JSON.parse(window.localStorage.getItem("superstore.basket") ?? "{}");

  expect(stored).toEqual({ [PUFFS]: { quantity: 2, missing_item_choice: "refund" } });
});

test("corrupted storage is read as an empty basket instead of crashing", async () => {
  window.localStorage.setItem("superstore.basket", "not json");

  vi.resetModules();
  const fresh = await import("./store");
  const { result } = renderHook(() => fresh.useBasketItems());

  expect(result.current).toEqual({});
});

test("storage holding something other than an object is read as an empty basket", async () => {
  window.localStorage.setItem("superstore.basket", JSON.stringify(["not", "a", "record"]));

  vi.resetModules();
  const fresh = await import("./store");
  const { result } = renderHook(() => fresh.useBasketItems());

  expect(result.current).toEqual({});
});

test("a line with no quantity or an invalid choice is dropped; a good one is kept", async () => {
  window.localStorage.setItem(
    "superstore.basket",
    JSON.stringify({
      [PUFFS]: { quantity: 2, missing_item_choice: "swap" },
      [CHIN_CHIN]: { quantity: 0, missing_item_choice: "cancel" },
    }),
  );

  vi.resetModules();
  const fresh = await import("./store");
  const { result } = renderHook(() => fresh.useBasketItems());

  expect(result.current).toEqual({ [PUFFS]: { quantity: 2, missing_item_choice: "swap" } });
});
