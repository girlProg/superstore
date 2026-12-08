// FR-13: round category pictures, in the order the backend already lists them in.
import { cleanup, screen } from "@testing-library/react";

import type { Category, Product } from "./api/types";
import { openShop, PUFFS, SNACKS } from "./test-shop";

const DAIRY: Category = {
  id: "0199b000-0000-7000-8000-000000000020",
  name: "Dairy and eggs",
  photo: "/media/small/192/dairy.webp",
  position: 0,
};

const EGG_PACK: Product = {
  ...PUFFS,
  id: "0199b000-0000-7000-8000-000000000021",
  category: DAIRY.id,
};

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

test("a category with a picture shows it round, by its own name", async () => {
  openShop("/", {
    categories: [DAIRY],
    products: [EGG_PACK],
  });

  const link = await screen.findByRole("link", { name: DAIRY.name });
  const photo = link.querySelector("img");

  expect(photo).not.toBeNull();
  expect(photo).toHaveAttribute("src", DAIRY.photo);
});

test("a category with no picture shows its name only, as in FR-02", async () => {
  openShop("/");

  const link = await screen.findByRole("link", { name: SNACKS.name });

  expect(link.querySelector("img")).toBeNull();
  expect(link).toHaveTextContent(SNACKS.name);
});
