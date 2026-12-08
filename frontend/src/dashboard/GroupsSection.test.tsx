// FR-18's dashboard section: staff add, rename and delete a category's groups.
import { cleanup, fireEvent, screen, waitFor } from "@testing-library/react";

import type { Category, Group } from "../api/types";
import { openShop, STAFF } from "../test-shop";

const DAIRY: Category = {
  id: "0199b000-0000-7000-9000-000000000010",
  name: "Dairy and eggs",
  photo: null,
};
const DRINKS: Category = {
  id: "0199b000-0000-7000-9000-000000000020",
  name: "Drinks",
  photo: null,
};
const EGGS: Group & { category: string } = {
  id: "0199b000-0000-7000-9000-000000000011",
  category: DAIRY.id,
  name: "Eggs",
};
const JUICE: Group & { category: string } = {
  id: "0199b000-0000-7000-9000-000000000021",
  category: DRINKS.id,
  name: "Juice",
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

test("the dashboard's menu offers Groups", async () => {
  openShop("/dashboard/store");

  expect(await screen.findByRole("link", { name: "Groups" })).toBeVisible();
});

test("a category's groups each show a form of their own", async () => {
  openShop("/dashboard/groups", { categories: [DAIRY, DRINKS], groups: [EGGS, JUICE] });

  expect(await screen.findByDisplayValue("Eggs")).toBeVisible();
  expect(screen.queryByDisplayValue("Juice")).not.toBeInTheDocument();
});

test("choosing another category shows that category's groups", async () => {
  openShop("/dashboard/groups", { categories: [DAIRY, DRINKS], groups: [EGGS, JUICE] });

  fireEvent.change(await screen.findByLabelText("Category"), { target: { value: DRINKS.id } });

  expect(await screen.findByDisplayValue("Juice")).toBeVisible();
  expect(screen.queryByDisplayValue("Eggs")).not.toBeInTheDocument();
});

test("a group is added with the session's token and then shows", async () => {
  const sent = openShop("/dashboard/groups", { categories: [DAIRY], groups: [] });

  fireEvent.change(await screen.findByLabelText("Name"), { target: { value: "Cheese" } });
  fireEvent.click(screen.getByRole("button", { name: "Add group" }));

  expect(await screen.findByRole("button", { name: "Delete" })).toBeVisible();
  expect(sent).toHaveLength(1);
  expect(sent[0]?.token).toBe(STAFF.csrf_token);
  expect(sent[0]?.body).toEqual({ name: "Cheese" });
});

test("renaming a group sends the change and keeps it showing", async () => {
  const sent = openShop("/dashboard/groups", { categories: [DAIRY], groups: [EGGS] });

  fireEvent.change(await screen.findByDisplayValue("Eggs"), { target: { value: "Free-range" } });
  fireEvent.click(screen.getByRole("button", { name: "Save" }));

  expect(await screen.findByText(/^Saved\./)).toBeVisible();
  expect(sent[0]?.body).toEqual({ name: "Free-range" });
  expect(screen.getByDisplayValue("Free-range")).toBeVisible();
});

test("deleting a group removes its form", async () => {
  openShop("/dashboard/groups", { categories: [DAIRY], groups: [EGGS] });

  fireEvent.click(await screen.findByRole("button", { name: "Delete" }));

  await waitFor(() => {
    expect(screen.queryByDisplayValue("Eggs")).not.toBeInTheDocument();
  });
});

test("a delete that cannot reach the backend says so", async () => {
  openShop("/dashboard/groups", {
    categories: [DAIRY],
    groups: [EGGS],
    unreachable: `/api/v1/categories/${DAIRY.id}/groups/${EGGS.id}/`,
  });

  fireEvent.click(await screen.findByRole("button", { name: "Delete" }));

  expect(await screen.findByText("Failed to fetch")).toBeVisible();
});

test("a refused change shows the backend's reason", async () => {
  openShop("/dashboard/groups", {
    categories: [DAIRY],
    groups: [EGGS],
    refusal: { status: 400, body: { name: ["This field may not be blank."] } },
  });

  fireEvent.click(await screen.findByRole("button", { name: "Save" }));

  expect(
    await screen.findByText("The change was not saved. This field may not be blank."),
  ).toBeVisible();
});

test("a change refused for an ended sign-in says so", async () => {
  openShop("/dashboard/groups", {
    categories: [DAIRY],
    groups: [EGGS],
    refusal: { status: 403, body: {} },
  });

  fireEvent.click(await screen.findByRole("button", { name: "Save" }));

  expect(
    await screen.findByText("Your sign-in has ended. Reload this page to sign in again."),
  ).toBeVisible();
});

test("a server error leaves out any reason", async () => {
  openShop("/dashboard/groups", {
    categories: [DAIRY],
    groups: [EGGS],
    refusal: { status: 500, body: {} },
  });

  fireEvent.click(await screen.findByRole("button", { name: "Save" }));

  expect(await screen.findByText("The change was not saved.")).toBeVisible();
});

test("with no categories there is nothing to add a group to", async () => {
  openShop("/dashboard/groups", { categories: [] });

  expect(await screen.findByRole("heading", { name: "Groups" })).toBeVisible();
  expect(screen.queryByRole("button", { name: "Add group" })).not.toBeInTheDocument();
});

test("a group added to a category with groups already keeps the others showing", async () => {
  openShop("/dashboard/groups", { categories: [DAIRY], groups: [EGGS] });

  fireEvent.change(await screen.findByDisplayValue(""), { target: { value: "Cheese" } });
  fireEvent.click(screen.getByRole("button", { name: "Add group" }));

  await waitFor(() => {
    expect(screen.getAllByRole("button", { name: "Delete" })).toHaveLength(2);
  });
  expect(screen.getByDisplayValue("Eggs")).toBeVisible();
});

test("renaming one of two groups leaves the other as it was", async () => {
  const cheese = { ...EGGS, id: "0199b000-0000-7000-9000-000000000012", name: "Cheese" };
  openShop("/dashboard/groups", { categories: [DAIRY], groups: [EGGS, cheese] });

  fireEvent.change(await screen.findByDisplayValue("Eggs"), { target: { value: "Free-range" } });
  fireEvent.click(first(screen.getAllByRole("button", { name: "Save" })));

  expect(await screen.findByText(/^Saved\./)).toBeVisible();
  expect(screen.getByDisplayValue("Cheese")).toBeVisible();
});
