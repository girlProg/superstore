// FR-11: staff manage promo banners in the dashboard.
import { cleanup, fireEvent, screen, waitFor } from "@testing-library/react";

import type { Banner } from "../api/types";
import { openShop, STAFF } from "../test-shop";

const SALE: Banner = {
  id: "0199b000-0000-7000-9000-000000000001",
  picture: "/media/banners/small/960/sale.jpg.webp",
  words: "Big sale",
  starts: "2026-01-01",
  ends: "2026-01-31",
  position: 0,
};

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

test("the dashboard's menu offers Banners", async () => {
  openShop("/dashboard");

  expect(await screen.findByRole("navigation")).toHaveTextContent("Banners");
});

test("every current banner shows a form of its own", async () => {
  openShop("/dashboard/banners", { banners: [SALE] });

  expect(await screen.findByDisplayValue("Big sale")).toBeVisible();
  expect(screen.getByRole("button", { name: "Save" })).toBeVisible();
  expect(screen.getByRole("button", { name: "Delete" })).toBeVisible();
});

test("adding a banner without a picture is refused", async () => {
  openShop("/dashboard/banners", { banners: [] });

  fireEvent.click(await screen.findByRole("button", { name: "Add banner" }));

  expect(await screen.findByText("Choose a picture.")).toBeVisible();
});

test("a new banner is sent as a file, with the session's token, and then shows in its own form", async () => {
  const sent = openShop("/dashboard/banners", { banners: [] });
  const picture = new File(["generated"], "sale.png", { type: "image/png" });

  fireEvent.change(await screen.findByLabelText("Picture"), { target: { files: [picture] } });
  fireEvent.change(screen.getByLabelText("Words"), { target: { value: "New sale" } });
  fireEvent.click(screen.getByRole("button", { name: "Add banner" }));

  // Saving a new banner adds its own form to the list, above a fresh blank one.
  expect(await screen.findByRole("button", { name: "Delete" })).toBeVisible();
  expect(sent).toHaveLength(1);
  expect(sent[0]?.token).toBe(STAFF.csrf_token);
  expect(sent[0]?.body).toBeInstanceOf(FormData);
});

test("editing a banner's words sends the change and keeps it showing", async () => {
  const sent = openShop("/dashboard/banners", { banners: [SALE] });

  fireEvent.change(await screen.findByDisplayValue("Big sale"), {
    target: { value: "Bigger sale" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Save" }));

  expect(await screen.findByText(/^Saved\./)).toBeVisible();
  expect(sent).toHaveLength(1);
  expect(await screen.findByDisplayValue("Bigger sale")).toBeVisible();
});

test("deleting a banner removes its form", async () => {
  openShop("/dashboard/banners", { banners: [SALE] });

  fireEvent.click(await screen.findByRole("button", { name: "Delete" }));

  await waitFor(() => {
    expect(screen.queryByDisplayValue("Big sale")).not.toBeInTheDocument();
  });
});

test("a refused change shows the backend's reason", async () => {
  openShop("/dashboard/banners", {
    banners: [SALE],
    refusal: { status: 400, body: { words: ["This field may not be blank."] } },
  });

  fireEvent.click(await screen.findByRole("button", { name: "Save" }));

  expect(
    await screen.findByText("The change was not saved. This field may not be blank."),
  ).toBeVisible();
});

test("each current banner gets its own form", async () => {
  const other = {
    ...SALE,
    id: "0199b000-0000-7000-9000-000000000002",
    words: "Other sale",
    position: 1,
  };
  openShop("/dashboard/banners", { banners: [SALE, other] });

  expect(await screen.findByDisplayValue("Big sale")).toBeVisible();
  expect(await screen.findByDisplayValue("Other sale")).toBeVisible();
  expect(await screen.findAllByRole("button", { name: "Save" })).toHaveLength(2);
});
