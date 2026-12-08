// FR-17: a product page shows every photo a product has, the first as the main one.
import { cleanup, fireEvent, screen } from "@testing-library/react";

import type { Product } from "./api/types";
import { openShop, PUFFS, SNACKS } from "./test-shop";

const MAIN = "/media/small/1080/one.webp";
const PHOTOS = [MAIN, "/media/small/1080/two.webp", "/media/small/1080/three.webp"];

const PICTURED: Product = { ...PUFFS, photo: MAIN };

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function scroller(): HTMLElement {
  const found = document.querySelector(".photo-scroller");
  if (!(found instanceof HTMLElement)) {
    throw new Error("No photo scroller found");
  }
  return found;
}

test("a product with just its main photo shows one photo and no dots", async () => {
  openShop(`/product/${PICTURED.id}`, { products: [PICTURED] });

  await screen.findByRole("heading", { name: PICTURED.name });
  expect(scroller().querySelectorAll("img")).toHaveLength(1);
  expect(document.querySelector(".photo-dots")).not.toBeInTheDocument();
});

test("a product with several photos shows them all, with a dot for each", async () => {
  openShop(`/product/${PICTURED.id}`, {
    products: [PICTURED],
    photos: { [PICTURED.id]: PHOTOS },
  });

  await screen.findByRole("heading", { name: PICTURED.name });
  const images = scroller().querySelectorAll("img");
  expect([...images].map((img) => img.getAttribute("src"))).toEqual(PHOTOS);
  expect(images[0]).toHaveAttribute("alt", PICTURED.name);
  expect(images[1]).toHaveAttribute("alt", "");

  const dots = document.querySelectorAll(".photo-dot");
  expect(dots).toHaveLength(3);
  expect(dots[0]).toHaveClass("photo-dot-shown");
  expect(dots[1]).not.toHaveClass("photo-dot-shown");
});

test("swiping to a photo moves its dot to the shown one", async () => {
  openShop(`/product/${PICTURED.id}`, {
    products: [PICTURED],
    photos: { [PICTURED.id]: PHOTOS },
  });
  await screen.findByRole("heading", { name: PICTURED.name });
  const strip = scroller();
  Object.defineProperty(strip, "clientWidth", { value: 300, configurable: true });

  Object.defineProperty(strip, "scrollLeft", { value: 600, configurable: true });
  fireEvent.scroll(strip);

  const dots = document.querySelectorAll(".photo-dot");
  expect(dots[2]).toHaveClass("photo-dot-shown");
});

test("a product with no photo at all shows its name on a plain tile, no dots", async () => {
  const noPhoto: Product = { ...PUFFS, category: SNACKS.id };
  openShop(`/product/${noPhoto.id}`, { products: [noPhoto] });

  await screen.findByRole("heading", { name: noPhoto.name });
  const tile = document.querySelector(".tile-name");
  expect(tile).toHaveTextContent(noPhoto.name);
  expect(document.querySelector(".photo-dots")).not.toBeInTheDocument();
});
