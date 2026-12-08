// FR-11: promo banners on the Home screen.
import { cleanup, screen } from "@testing-library/react";

import type { Banner } from "./api/types";
import { openShop } from "./test-shop";

const SALE: Banner = {
  id: "0199b000-0000-7000-8000-000000000010",
  picture: "/media/small/960/sale.webp",
  words: "Get 5% off your first order",
  starts: "2026-01-01",
  ends: "2026-12-31",
  position: 0,
};

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

test("a current banner shows its photo and words on the Home screen", async () => {
  openShop("/", { banners: [SALE] });

  const words = await screen.findByText(SALE.words);
  const card = words.closest("li");
  if (card === null) {
    throw new Error("No banner card found");
  }
  const photo = card.querySelector("img");
  expect(photo).toHaveAttribute("src", SALE.picture);
});

test("with no banners, the Home screen shows no banner row", async () => {
  openShop("/");

  await screen.findByRole("heading", { name: "Snacks" });
  expect(screen.queryByRole("list", { name: "Promotions" })).not.toBeInTheDocument();
});
