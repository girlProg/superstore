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

function first<T>(list: T[]): T {
  const item = list[0];
  if (item === undefined) throw new Error("No field was found.");
  return item;
}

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

test("a banner's dates and position can be changed", async () => {
  openShop("/dashboard/banners", { banners: [SALE] });

  const starts = first(await screen.findAllByLabelText("Starts"));
  fireEvent.change(starts, { target: { value: "2026-02-01" } });
  fireEvent.change(first(screen.getAllByLabelText("Ends")), { target: { value: "2026-02-28" } });
  fireEvent.change(first(screen.getAllByLabelText("Position")), { target: { value: "3" } });
  fireEvent.click(first(screen.getAllByRole("button", { name: "Save" })));

  expect(await screen.findByText(/^Saved\./)).toBeVisible();
  expect(first(screen.getAllByLabelText("Starts"))).toHaveValue("2026-02-01");
  expect(first(screen.getAllByLabelText("Position"))).toHaveValue(3);
});

test("a delete that cannot reach the backend says so", async () => {
  openShop("/dashboard/banners", {
    banners: [SALE],
    unreachable: `/api/v1/banners/${SALE.id}/`,
  });

  fireEvent.click(await screen.findByRole("button", { name: "Delete" }));

  expect(await screen.findByText("Failed to fetch")).toBeVisible();
});

test("a change refused for an ended sign-in says so", async () => {
  openShop("/dashboard/banners", { banners: [SALE], refusal: { status: 403, body: {} } });

  fireEvent.click(await screen.findByRole("button", { name: "Save" }));

  expect(
    await screen.findByText("Your sign-in has ended. Reload this page to sign in again."),
  ).toBeVisible();
});
