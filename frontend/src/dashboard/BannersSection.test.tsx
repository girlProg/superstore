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

function first<T>(list: T[]): T {
  const item = list[0];
  if (item === undefined) throw new Error("No field was found.");
  return item;
}

test("the dashboard's menu offers Banners", async () => {
  openShop("/dashboard/store");

  expect(await screen.findByRole("link", { name: "Banners" })).toBeVisible();
});

test("every current banner shows a form of its own", async () => {
  openShop("/dashboard/banners", { banners: [SALE] });

  expect(await screen.findByDisplayValue("Big sale")).toBeVisible();
  expect(screen.getByRole("button", { name: "Delete" })).toBeVisible();
});

test("adding a banner without a picture is refused", async () => {
  const sent = openShop("/dashboard/banners", { banners: [] });

  fireEvent.click(await screen.findByRole("button", { name: "Add banner" }));

  expect(await screen.findByText("Choose a picture.")).toBeVisible();
  expect(sent).toHaveLength(0);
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
  expect(sent[0]?.token).toBe(STAFF.csrf_token);
});

test("deleting a banner removes its form", async () => {
  openShop("/dashboard/banners", { banners: [SALE] });

  fireEvent.click(await screen.findByRole("button", { name: "Delete" }));

  await waitFor(() => {
    expect(screen.queryByDisplayValue("Big sale")).not.toBeInTheDocument();
  });
});

test("a delete that fails to reach the backend shows that", async () => {
  openShop("/dashboard/banners", {
    banners: [SALE],
    unreachable: `/api/v1/banners/${SALE.id}/`,
  });

  fireEvent.click(await screen.findByRole("button", { name: "Delete" }));

  expect(await screen.findByText("Failed to fetch")).toBeVisible();
});

test("a banner's dates and position can be changed", async () => {
  openShop("/dashboard/banners", { banners: [SALE] });
  await screen.findByDisplayValue("Big sale");

  fireEvent.change(first(screen.getAllByLabelText("Starts")), {
    target: { value: "2026-02-01" },
  });
  fireEvent.change(first(screen.getAllByLabelText("Ends")), { target: { value: "2026-02-28" } });
  fireEvent.change(first(screen.getAllByLabelText("Position")), { target: { value: "2" } });

  expect(first(screen.getAllByLabelText("Starts"))).toHaveValue("2026-02-01");
  expect(first(screen.getAllByLabelText("Ends"))).toHaveValue("2026-02-28");
  expect(first(screen.getAllByLabelText("Position"))).toHaveValue(2);
});

test("a change refused for an ended sign-in says so", async () => {
  openShop("/dashboard/banners", {
    banners: [SALE],
    refusal: { status: 403, body: { detail: "Forbidden" } },
  });

  fireEvent.click(await screen.findByRole("button", { name: "Save" }));

  expect(
    await screen.findByText("Your sign-in has ended. Reload this page to sign in again."),
  ).toBeVisible();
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

test("a server error leaves out any reason", async () => {
  openShop("/dashboard/banners", {
    banners: [SALE],
    refusal: { status: 500, body: { detail: "Server error" } },
  });

  fireEvent.click(await screen.findByRole("button", { name: "Save" }));

  expect(await screen.findByText("The change was not saved.")).toBeVisible();
});

test("clearing the picture field leaves none chosen", async () => {
  openShop("/dashboard/banners", { banners: [] });

  const field = await screen.findByLabelText("Picture");
  fireEvent.change(field, { target: { files: [] } });

  expect(field).toHaveValue("");
});

test("each current banner gets its own form", async () => {
  const other: Banner = { ...SALE, id: "0199b000-0000-7000-9000-000000000002", words: "Clearance" };
  openShop("/dashboard/banners", { banners: [SALE, other] });

  expect(await screen.findByDisplayValue("Big sale")).toBeVisible();
  expect(screen.getByDisplayValue("Clearance")).toBeVisible();
});
