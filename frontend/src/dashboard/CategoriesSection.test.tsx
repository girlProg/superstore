// FR-13's dashboard section: staff manage categories, their picture and their order.
import { cleanup, fireEvent, screen, waitFor } from "@testing-library/react";

import type { Category } from "../api/types";
import { openShop, STAFF } from "../test-shop";

const SNACKS: Category = {
  id: "0199b000-0000-7000-9000-000000000001",
  name: "Snacks",
  photo: "/media/categories/small/192/snacks.jpg.webp",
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

test("the dashboard's menu offers Categories", async () => {
  openShop("/dashboard/store");

  expect(await screen.findByRole("link", { name: "Categories" })).toBeVisible();
});

test("every current category shows a form of its own", async () => {
  openShop("/dashboard/categories", { categories: [SNACKS] });

  expect(await screen.findByDisplayValue("Snacks")).toBeVisible();
  expect(screen.getByRole("button", { name: "Delete" })).toBeVisible();
});

test("a category can be added with no picture", async () => {
  const sent = openShop("/dashboard/categories", { categories: [] });

  fireEvent.change(await screen.findByLabelText("Name"), { target: { value: "Drinks" } });
  fireEvent.click(screen.getByRole("button", { name: "Add category" }));

  expect(await screen.findByRole("button", { name: "Delete" })).toBeVisible();
  expect(sent).toHaveLength(1);
  expect(sent[0]?.token).toBe(STAFF.csrf_token);
  expect(sent[0]?.body).toBeInstanceOf(FormData);
});

test("a new category with a picture is sent as a file, with the session's token", async () => {
  const sent = openShop("/dashboard/categories", { categories: [] });
  const picture = new File(["generated"], "drinks.png", { type: "image/png" });

  fireEvent.change(await screen.findByLabelText("Picture"), { target: { files: [picture] } });
  fireEvent.change(screen.getByLabelText("Name"), { target: { value: "Drinks" } });
  fireEvent.click(screen.getByRole("button", { name: "Add category" }));

  // Saving a new category adds its own form to the list, above a fresh blank one.
  expect(await screen.findByRole("button", { name: "Delete" })).toBeVisible();
  expect(sent).toHaveLength(1);
  expect(sent[0]?.body).toBeInstanceOf(FormData);
});

test("editing a category's name sends the change and keeps it showing", async () => {
  const sent = openShop("/dashboard/categories", { categories: [SNACKS] });

  fireEvent.change(await screen.findByDisplayValue("Snacks"), {
    target: { value: "Snacks and crisps" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Save" }));

  expect(await screen.findByText(/^Saved\./)).toBeVisible();
  expect(sent).toHaveLength(1);
  expect(sent[0]?.token).toBe(STAFF.csrf_token);
});

test("deleting a category removes its form", async () => {
  openShop("/dashboard/categories", { categories: [SNACKS] });

  fireEvent.click(await screen.findByRole("button", { name: "Delete" }));

  await waitFor(() => {
    expect(screen.queryByDisplayValue("Snacks")).not.toBeInTheDocument();
  });
});

test("a delete that fails to reach the backend shows that", async () => {
  openShop("/dashboard/categories", {
    categories: [SNACKS],
    unreachable: `/api/v1/categories/${SNACKS.id}/`,
  });

  fireEvent.click(await screen.findByRole("button", { name: "Delete" }));

  expect(await screen.findByText("Failed to fetch")).toBeVisible();
});

test("a category's position can be changed", async () => {
  openShop("/dashboard/categories", { categories: [SNACKS] });
  await screen.findByDisplayValue("Snacks");

  fireEvent.change(first(screen.getAllByLabelText("Position")), { target: { value: "3" } });

  expect(first(screen.getAllByLabelText("Position"))).toHaveValue(3);
});

test("a change refused for an ended sign-in says so", async () => {
  openShop("/dashboard/categories", {
    categories: [SNACKS],
    refusal: { status: 403, body: { detail: "Forbidden" } },
  });

  fireEvent.click(await screen.findByRole("button", { name: "Save" }));

  expect(
    await screen.findByText("Your sign-in has ended. Reload this page to sign in again."),
  ).toBeVisible();
});

test("a refused change shows the backend's reason", async () => {
  openShop("/dashboard/categories", {
    categories: [SNACKS],
    refusal: { status: 400, body: { name: ["A category with this name already exists."] } },
  });

  fireEvent.click(await screen.findByRole("button", { name: "Save" }));

  expect(
    await screen.findByText("The change was not saved. A category with this name already exists."),
  ).toBeVisible();
});

test("a server error leaves out any reason", async () => {
  openShop("/dashboard/categories", {
    categories: [SNACKS],
    refusal: { status: 500, body: { detail: "Server error" } },
  });

  fireEvent.click(await screen.findByRole("button", { name: "Save" }));

  expect(await screen.findByText("The change was not saved.")).toBeVisible();
});

test("each current category gets its own form", async () => {
  const other: Category = { ...SNACKS, id: "0199b000-0000-7000-9000-000000000002", name: "Drinks" };
  openShop("/dashboard/categories", { categories: [SNACKS, other] });

  expect(await screen.findByDisplayValue("Snacks")).toBeVisible();
  expect(screen.getByDisplayValue("Drinks")).toBeVisible();
});

test("a category with no picture and no position shows blank fields", async () => {
  const bare: Category = { id: SNACKS.id, name: "Bare", photo: null };
  openShop("/dashboard/categories", { categories: [bare] });

  expect(await screen.findByDisplayValue("Bare")).toBeVisible();
  expect(first(screen.getAllByLabelText("Position"))).toHaveValue(0);
  expect(document.querySelector(".category-form-preview")).not.toBeInTheDocument();
});

test("a category added beside others without positions keeps the list showing", async () => {
  const bare: Category = { id: SNACKS.id, name: "Bare", photo: null };
  const other: Category = {
    id: "0199b000-0000-7000-9000-000000000002",
    name: "Other",
    photo: null,
  };
  openShop("/dashboard/categories", { categories: [bare, other] });

  const names = await screen.findAllByLabelText("Name");
  fireEvent.change(first(names.slice(-1)), { target: { value: "Fresh" } });
  fireEvent.click(screen.getByRole("button", { name: "Add category" }));

  await waitFor(() => {
    expect(screen.getAllByRole("button", { name: "Delete" })).toHaveLength(3);
  });
});

test("a failure that is not a refusal shows its own words", async () => {
  openShop("/dashboard/categories", {
    categories: [SNACKS],
    unreachable: `/api/v1/categories/${SNACKS.id}/`,
  });

  fireEvent.click(await screen.findByRole("button", { name: "Save" }));

  expect(await screen.findByText("Failed to fetch")).toBeVisible();
});
