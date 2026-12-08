// FR-04: the basket kept on the phone, and every screen that adds to or shows it.
import { cleanup, fireEvent, screen, waitFor, within } from "@testing-library/react";

import type { Product } from "./api/types";
import { clearBasketForTests } from "./basket/store";
import { openShop, PUFFS, SNACKS } from "./test-shop";

const CHIN_CHIN: Product = {
  id: "0199b000-0000-7000-8000-000000000003",
  name: "Chin chin",
  size: "200 g",
  price: "200.00",
  photo: "/media/small/480/chin.webp",
  category: SNACKS.id,
  out_of_stock: false,
};

const ALMONDS: Product = {
  ...PUFFS,
  id: "0199b000-0000-7000-8000-000000000004",
  name: "Almonds",
  out_of_stock: true,
};

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  clearBasketForTests();
});

// Basket items are plain `<li>`s with no accessible name of their own, as the
// acceptance tests also find them: by the text they hold, not by role alone.
function row(name: string): HTMLElement {
  const match = screen.getAllByRole("listitem").find((item) => item.textContent.includes(name));
  if (match === undefined) {
    throw new Error(`No basket row found for ${name}`);
  }
  return match;
}

test("the plus on a card adds the product and becomes a stepper", async () => {
  openShop("/");

  fireEvent.click(await screen.findByRole("button", { name: "Add Cheese puffs" }));
  expect(screen.getByLabelText("Quantity of Cheese puffs")).toHaveTextContent("1");

  fireEvent.click(screen.getByRole("button", { name: "Add Cheese puffs" }));
  expect(screen.getByLabelText("Quantity of Cheese puffs")).toHaveTextContent("2");

  fireEvent.click(screen.getByRole("button", { name: "Remove one Cheese puffs" }));
  expect(screen.getByLabelText("Quantity of Cheese puffs")).toHaveTextContent("1");

  fireEvent.click(screen.getByRole("button", { name: "Remove one Cheese puffs" }));
  expect(screen.queryByLabelText("Quantity of Cheese puffs")).not.toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Add Cheese puffs" })).toBeVisible();
});

test("an out-of-stock product has no add button", async () => {
  openShop("/", { products: [ALMONDS] });

  expect(await screen.findByRole("link", { name: /Almonds/ })).toBeVisible();
  expect(screen.queryByRole("button", { name: "Add Almonds" })).not.toBeInTheDocument();
});

test("the basket button is hidden until something is added, then shows the count", async () => {
  openShop("/");

  expect(await screen.findByRole("link", { name: /Cheese puffs/ })).toBeVisible();
  expect(screen.queryByRole("link", { name: /^Basket/ })).not.toBeInTheDocument();

  fireEvent.click(screen.getByRole("button", { name: "Add Cheese puffs" }));

  expect(await screen.findByRole("link", { name: /^Basket\D*1/ })).toBeVisible();
});

test("the product page's quantity control adds the chosen amount, once, at the foot", async () => {
  openShop(`/product/${PUFFS.id}`);
  await screen.findByRole("heading", { name: PUFFS.name });
  const addToBasket = screen.getByRole("button", { name: "Add to basket" });
  const fewer = screen.getByRole("button", { name: "One fewer" });
  const more = screen.getByRole("button", { name: "One more" });

  expect(fewer).toBeDisabled();
  fireEvent.click(more);
  fireEvent.click(more);
  fireEvent.click(fewer);
  expect(screen.getByLabelText("Quantity")).toHaveTextContent("2");

  fireEvent.click(addToBasket);
  expect(screen.getByLabelText("Quantity")).toHaveTextContent("1");

  fireEvent.click(screen.getByRole("link", { name: /^Basket/ }));

  expect(await screen.findByRole("heading", { name: "Basket" })).toBeVisible();
  expect(await screen.findByLabelText(`Quantity of ${PUFFS.name}`)).toHaveTextContent("2");
});

test("an out-of-stock product page has no add-to-basket control", async () => {
  openShop(`/product/${PUFFS.id}`, { products: [{ ...PUFFS, out_of_stock: true }] });

  const page = await screen.findByRole("heading", { name: PUFFS.name });
  expect(page).toBeVisible();
  expect(screen.queryByRole("button", { name: "Add to basket" })).not.toBeInTheDocument();
});

test("the basket screen lists each item, its price and the subtotal from the shelf", async () => {
  openShop("/", { products: [PUFFS, CHIN_CHIN] });
  fireEvent.click(await screen.findByRole("button", { name: "Add Cheese puffs" }));
  fireEvent.click(screen.getByRole("button", { name: "Add Chin chin" }));

  fireEvent.click(screen.getByRole("link", { name: /^Basket\D*2/ }));

  expect(await screen.findByRole("heading", { name: "Basket" })).toBeVisible();
  await waitFor(() => {
    expect(screen.getAllByRole("listitem")).toHaveLength(2);
  });
  const puffsRow = row("Cheese puffs");
  expect(puffsRow).toHaveTextContent("1,700.50");
  const chinRow = row("Chin chin");
  expect(chinRow).toHaveTextContent("200");
  expect(within(chinRow).getByRole("img")).toBeVisible();
  expect(screen.getByText("Subtotal").closest("p")).toHaveTextContent("1,900.50");
});

test("minus at one becomes a bin that removes the item", async () => {
  openShop("/", { products: [PUFFS] });
  fireEvent.click(await screen.findByRole("button", { name: "Add Cheese puffs" }));
  fireEvent.click(screen.getByRole("link", { name: /^Basket/ }));
  await screen.findByRole("heading", { name: "Basket" });

  expect(await screen.findByRole("button", { name: "Remove Cheese puffs" })).toBeVisible();
  expect(screen.queryByRole("button", { name: "Remove one Cheese puffs" })).not.toBeInTheDocument();

  fireEvent.click(screen.getByRole("button", { name: "Remove Cheese puffs" }));

  expect(await screen.findByText("Your basket is empty.")).toBeVisible();
});

test("a missing-item choice offers the three choices and keeps the one picked", async () => {
  openShop("/", { products: [PUFFS] });
  fireEvent.click(await screen.findByRole("button", { name: "Add Cheese puffs" }));
  fireEvent.click(screen.getByRole("link", { name: /^Basket/ }));
  await screen.findByRole("heading", { name: "Basket" });

  fireEvent.click(await screen.findByText("Swap for something similar"));
  fireEvent.click(await screen.findByText("Ask me first"));

  expect(await screen.findByText("Ask me first")).toBeVisible();
  expect(screen.queryByText("Swap for something similar")).not.toBeInTheDocument();
});

test("Add items goes back to the shop without losing the basket", async () => {
  openShop("/", { products: [PUFFS] });
  fireEvent.click(await screen.findByRole("button", { name: "Add Cheese puffs" }));
  fireEvent.click(screen.getByRole("link", { name: /^Basket/ }));
  await screen.findByRole("heading", { name: "Basket" });

  fireEvent.click(await screen.findByRole("link", { name: "Add items" }));

  await waitFor(() => {
    expect(window.location.pathname).toBe("/");
  });
  expect(screen.getByLabelText("Quantity of Cheese puffs")).toHaveTextContent("1");
});

test("an empty basket invites the shopper back to the shop", async () => {
  openShop("/basket");

  expect(await screen.findByRole("heading", { name: "Basket" })).toBeVisible();
  expect(screen.getByText("Your basket is empty.")).toBeVisible();
  expect(screen.getByRole("link", { name: "Add items" })).toBeVisible();
});

test("a basket that cannot reach the server for prices blames the connection", async () => {
  openShop("/", { products: [PUFFS], unreachable: "/api/v1/basket/" });
  fireEvent.click(await screen.findByRole("button", { name: "Add Cheese puffs" }));

  fireEvent.click(screen.getByRole("link", { name: /^Basket/ }));

  expect(await screen.findByText(/This could not be loaded/)).toBeVisible();
});

test("the floating basket button is hidden on the dashboard and the basket screen", async () => {
  openShop("/");
  fireEvent.click(await screen.findByRole("button", { name: "Add Cheese puffs" }));
  expect(await screen.findByRole("link", { name: /^Basket\D*1/ })).toBeVisible();

  fireEvent.click(screen.getByRole("link", { name: /^Basket/ }));
  await screen.findByRole("heading", { name: "Basket" });
  expect(screen.queryByRole("link", { name: /^Basket/ })).not.toBeInTheDocument();

  window.history.pushState(null, "", "/dashboard");
  window.dispatchEvent(new PopStateEvent("popstate"));

  expect(await screen.findByRole("heading", { name: "Dashboard" })).toBeVisible();
  expect(screen.queryByRole("link", { name: /^Basket/ })).not.toBeInTheDocument();
});
