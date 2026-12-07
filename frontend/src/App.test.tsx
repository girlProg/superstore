// FR-02 and FR-10: the shop's screens, drawn from what the backend answers.
import { cleanup, fireEvent, screen, waitFor } from "@testing-library/react";

import { openShop, PUFFS, SNACKS, STORE } from "./test-shop";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

test("the home screen shows the store from its settings and a row for the category", async () => {
  openShop("/");

  expect(await screen.findByRole("heading", { name: SNACKS.name })).toBeVisible();
  expect(screen.getByRole("banner")).toHaveTextContent("1 Generated Road");
  expect(screen.getByRole("link", { name: /Cheese puffs/ })).toHaveTextContent("₦1,700.50");
  expect(document.title).toBe(STORE.name);
});

test("an empty shelf says so", async () => {
  openShop("/", { products: [] });

  expect(await screen.findByText("There are no products on the shelf yet.")).toBeVisible();
});

test("searching from home shows the results, and Back returns to home", async () => {
  openShop("/");
  const box = screen.findByRole("searchbox");

  fireEvent.change(await box, { target: { value: "puff" } });
  fireEvent.submit(screen.getByRole("search"));

  expect(await screen.findByText("1 product")).toBeVisible();
  expect(window.location.search).toBe("?q=puff");
  fireEvent.click(screen.getByRole("button", { name: "Back" }));
  await waitFor(() => {
    expect(window.location.pathname).toBe("/");
  });
});

test("a search that finds nothing says what was typed", async () => {
  openShop("/search?q=garri", { products: [] });

  expect(await screen.findByText(/Nothing on the shelf matches “garri”/)).toBeVisible();
});

test("an empty search asks for part of a name", async () => {
  openShop("/search");

  expect(await screen.findByText("Type part of a product’s name.")).toBeVisible();
});

test("closing a product page opened from its own address goes home", async () => {
  openShop(`/product/${PUFFS.id}`);
  expect(await screen.findByRole("heading", { name: PUFFS.name })).toBeVisible();

  fireEvent.click(screen.getByRole("button", { name: "Close" }));

  expect(window.location.pathname).toBe("/");
});

test.each(["0199b000-0000-7000-8000-00000000ffff", "snacks"])(
  "a category address that leads nowhere says it is not on the shelf: %s",
  async (id) => {
    openShop(`/category/${id}`);

    expect(await screen.findByText("This category is not on the shelf.")).toBeVisible();
  },
);

test("a product that is not there says so", async () => {
  openShop("/product/0199b000-0000-7000-8000-00000000ffff");

  expect(await screen.findByText("This product is not on the shelf.")).toBeVisible();
});

test("a product that cannot be reached blames the connection", async () => {
  openShop(`/product/${PUFFS.id}`, { unreachable: `/api/v1/products/${PUFFS.id}/` });

  expect(await screen.findByText(/This could not be loaded/)).toBeVisible();
});

// A shop with nothing set yet, and a product with no size: FR-01 allows an empty one.
test("nothing that is not set is drawn", async () => {
  openShop("/", {
    store: { ...STORE, name: "", address: "", opening_hours: null },
    products: [{ ...PUFFS, size: "", photo: "/media/small/480/puffs.webp", out_of_stock: true }],
  });

  const card = await screen.findByRole("link", { name: /Cheese puffs/ });

  expect(card).toHaveTextContent(/^₦1,700\.50Cheese puffsOut of stock$/);
  expect(screen.getByRole("searchbox")).toHaveAccessibleName("Search");
  expect(screen.getByRole("banner")).toHaveTextContent(/^$/);
});

test("a tap on a card opens the product; a tap for a new tab is left to the browser", async () => {
  openShop("/");
  const card = await screen.findByRole("link", { name: /Cheese puffs/ });

  const leftAlone = fireEvent.click(card, { metaKey: true });
  expect(window.location.pathname).toBe("/");
  fireEvent.click(card);

  expect(leftAlone).toBe(true);
  expect(window.location.pathname).toBe(`/product/${PUFFS.id}`);
  expect(await screen.findByRole("heading", { name: PUFFS.name })).toBeVisible();
});

// FR-15: the product page's row of other products from its category.
test("a product page shows its similar products in a row, each opening its own page", async () => {
  const chinChin = { ...PUFFS, id: "0199b000-0000-7000-8000-000000000003", name: "Chin chin" };
  openShop(`/product/${PUFFS.id}`, { similar: [chinChin] });

  const row = await screen.findByRole("region", { name: "Similar products" });

  expect(row).toHaveTextContent("Chin chin");
  fireEvent.click(screen.getByRole("link", { name: /Chin chin/ }));
  expect(window.location.pathname).toBe(`/product/${chinChin.id}`);
});

test("a product with no similar products shows no row", async () => {
  openShop(`/product/${PUFFS.id}`);

  expect(await screen.findByRole("heading", { name: PUFFS.name })).toBeVisible();
  expect(screen.queryByRole("region", { name: "Similar products" })).not.toBeInTheDocument();
});
