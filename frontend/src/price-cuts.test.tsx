// FR-12: price cuts with the old price struck through and a percentage off badge.
import { cleanup, screen } from "@testing-library/react";

import { openShop, PUFFS } from "./test-shop";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

test("a product with an active cut shows the cut price, the old price struck through and the percentage off", async () => {
  openShop("/", {
    products: [{ ...PUFFS, cut_price: "1275.00", percent_off: 25 }],
  });

  const card = await screen.findByRole("link", { name: /Cheese puffs/ });

  expect(card).toHaveTextContent("₦1,275");
  expect(card).toHaveTextContent("₦1,700.50");
  expect(card).toHaveTextContent("25% off");
});

test("a product with no active cut shows the normal price only", async () => {
  openShop("/");

  const card = await screen.findByRole("link", { name: /Cheese puffs/ });

  expect(card).toHaveTextContent("₦1,700.50");
  expect(card).not.toHaveTextContent("off");
});

test("the product page shows the cut price the same way", async () => {
  openShop(`/product/${PUFFS.id}`, {
    products: [{ ...PUFFS, cut_price: "1275.00", percent_off: 25 }],
  });

  const page = await screen.findByRole("heading", { name: PUFFS.name });

  expect(page.closest("article")).toHaveTextContent("₦1,275");
  expect(page.closest("article")).toHaveTextContent("₦1,700.50");
  expect(page.closest("article")).toHaveTextContent("25% off");
});
