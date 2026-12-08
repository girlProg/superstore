// FR-18: groups inside a category, each in its own row, on the home screen.
import { cleanup, screen, within } from "@testing-library/react";

import type { Group, Product } from "./api/types";
import { openShop, SNACKS } from "./test-shop";

const DAIRY = { id: "0199b000-0000-7000-8000-000000000010", name: "Dairy and eggs", photo: null };

const EGGS: Group & { category: string } = {
  id: "0199b000-0000-7000-8000-000000000011",
  category: DAIRY.id,
  name: "Eggs",
};
const CHEESE: Group & { category: string } = {
  id: "0199b000-0000-7000-8000-000000000012",
  category: DAIRY.id,
  name: "Cheese",
};

function product(partial: Partial<Product> & { id: string; name: string }): Product {
  return {
    size: "",
    price: "200.00",
    photo: null,
    photos: [],
    category: DAIRY.id,
    group: null,
    out_of_stock: false,
    cut_price: null,
    percent_off: null,
    ...partial,
  };
}

const EGG_PACK = product({
  id: "0199b000-0000-7000-8000-000000000013",
  name: "Egg pack",
  group: EGGS.id,
});
const CHEDDAR = product({
  id: "0199b000-0000-7000-8000-000000000014",
  name: "Cheddar",
  group: CHEESE.id,
});
const PARSLEY = product({ id: "0199b000-0000-7000-8000-000000000015", name: "Parsley" });

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function groupBox(name: string): HTMLElement {
  const box = screen.getByRole("heading", { name }).closest("li");
  if (box === null) {
    throw new Error(`No group box found for ${name}`);
  }
  return box;
}

test("a category with two groups shows each group's products in its own row", async () => {
  openShop("/", {
    categories: [DAIRY],
    products: [EGG_PACK, CHEDDAR],
    groups: [EGGS, CHEESE],
  });

  await screen.findByRole("heading", { name: "Eggs" });
  const eggsBox = groupBox("Eggs");
  const cheeseBox = groupBox("Cheese");

  expect(within(eggsBox).getByRole("link", { name: /Egg pack/ })).toBeVisible();
  expect(within(cheeseBox).getByRole("link", { name: /Cheddar/ })).toBeVisible();
  expect(within(eggsBox).queryByText("Cheddar")).not.toBeInTheDocument();
});

test("a product in a category but in no group still shows in that category", async () => {
  openShop("/", {
    categories: [DAIRY],
    products: [EGG_PACK, PARSLEY],
    groups: [EGGS],
  });

  expect(await screen.findByRole("heading", { name: "Dairy and eggs" })).toBeVisible();
  expect(screen.getByRole("link", { name: /Parsley/ })).toBeVisible();
  expect(await screen.findByRole("link", { name: /Egg pack/ })).toBeVisible();
});

test("a category with no groups shows one plain row, as before", async () => {
  openShop("/");

  expect(await screen.findByRole("heading", { name: SNACKS.name })).toBeVisible();
  expect(screen.getByRole("link", { name: /Cheese puffs/ })).toBeVisible();
  expect(document.querySelector(".group-box")).not.toBeInTheDocument();
});

test("a category's own screen shows each group's row and the products in no group", async () => {
  openShop(`/category/${DAIRY.id}`, {
    categories: [DAIRY],
    products: [EGG_PACK, CHEDDAR, PARSLEY],
    groups: [EGGS, CHEESE],
  });

  expect(await screen.findByRole("heading", { name: "Eggs" })).toBeVisible();
  expect(screen.getByRole("heading", { name: "Cheese" })).toBeVisible();
  expect(screen.getByRole("link", { name: /Parsley/ })).toBeVisible();
});

test("a category's own screen leaves out a group with no products", async () => {
  openShop(`/category/${DAIRY.id}`, {
    categories: [DAIRY],
    products: [EGG_PACK],
    groups: [EGGS, CHEESE],
  });

  expect(await screen.findByRole("heading", { name: "Eggs" })).toBeVisible();
  expect(screen.queryByRole("heading", { name: "Cheese" })).not.toBeInTheDocument();
});

test("an address that is no category says so", async () => {
  openShop("/category/0199b000-0000-7000-8000-0000000000ff", { categories: [DAIRY] });

  expect(await screen.findByText("This category is not on the shelf.")).toBeVisible();
});
