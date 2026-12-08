// FR-17: staff add, reorder and remove a product's extra photos in the dashboard.
import { cleanup, fireEvent, screen, waitFor } from "@testing-library/react";

import type { ProductPhoto } from "../api/types";
import { openShop, PUFFS, STAFF } from "../test-shop";

const FIRST: ProductPhoto = {
  id: "0199b000-0000-7000-9300-000000000001",
  photo: "/a.jpg",
  position: 0,
};
const SECOND: ProductPhoto = {
  id: "0199b000-0000-7000-9300-000000000002",
  photo: "/b.jpg",
  position: 1,
};

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

async function pickPuffs() {
  fireEvent.change(await screen.findByLabelText("Find a product"), {
    target: { value: "Cheese" },
  });
  fireEvent.click(await screen.findByRole("button", { name: "Cheese puffs (Big)" }));
}

function at<T>(list: T[], index: number): T {
  const item = list[index];
  if (item === undefined) throw new Error("No such item was found.");
  return item;
}

test("the dashboard's menu offers Product photos", async () => {
  openShop("/dashboard/store");

  expect(await screen.findByRole("link", { name: "Product photos" })).toBeVisible();
});

test("picking a product shows its current extra photos", async () => {
  openShop("/dashboard/photos", { extraPhotos: { [PUFFS.id]: [FIRST, SECOND] } });

  await pickPuffs();

  expect(await screen.findByRole("heading", { name: "Cheese puffs (Big)" })).toBeVisible();
  expect(screen.getAllByRole("button", { name: "Delete" })).toHaveLength(2);
});

test("adding a photo is sent as a file, with the session's token, and then shows", async () => {
  const sent = openShop("/dashboard/photos", { extraPhotos: { [PUFFS.id]: [] } });
  await pickPuffs();
  const picture = new File(["generated"], "extra.png", { type: "image/png" });

  fireEvent.change(await screen.findByLabelText("Add a photo"), { target: { files: [picture] } });

  expect(await screen.findByRole("button", { name: "Delete" })).toBeVisible();
  expect(sent).toHaveLength(1);
  expect(sent[0]?.token).toBe(STAFF.csrf_token);
  expect(sent[0]?.body).toBeInstanceOf(FormData);
});

test("a refused photo shows the backend's reason", async () => {
  const sent = openShop("/dashboard/photos", {
    extraPhotos: { [PUFFS.id]: [] },
    refusal: { status: 400, body: { photo: ["This field is required."] } },
  });
  await pickPuffs();
  const picture = new File(["generated"], "extra.png", { type: "image/png" });

  fireEvent.change(await screen.findByLabelText("Add a photo"), { target: { files: [picture] } });

  expect(
    await screen.findByText("The change was not saved. This field is required."),
  ).toBeVisible();
  expect(sent).toHaveLength(1);
});

test("moving a photo later swaps it with its neighbour", async () => {
  openShop("/dashboard/photos", { extraPhotos: { [PUFFS.id]: [FIRST, SECOND] } });
  await pickPuffs();

  fireEvent.click(at(await screen.findAllByRole("button", { name: "Move later" }), 0));

  await waitFor(() => {
    expect(at(screen.getAllByRole("button", { name: "Move earlier" }), 1)).not.toBeDisabled();
  });
});

test("deleting a photo removes it from the list", async () => {
  openShop("/dashboard/photos", { extraPhotos: { [PUFFS.id]: [FIRST, SECOND] } });
  await pickPuffs();

  fireEvent.click(at(await screen.findAllByRole("button", { name: "Delete" }), 0));

  await waitFor(() => {
    expect(screen.getAllByRole("button", { name: "Delete" })).toHaveLength(1);
  });
});

test("a move refused for an ended sign-in says so", async () => {
  openShop("/dashboard/photos", {
    extraPhotos: { [PUFFS.id]: [FIRST, SECOND] },
    refusal: { status: 403, body: { detail: "Forbidden" } },
  });
  await pickPuffs();

  fireEvent.click(at(await screen.findAllByRole("button", { name: "Move later" }), 0));

  expect(
    await screen.findByText("Your sign-in has ended. Reload this page to sign in again."),
  ).toBeVisible();
});

test("a delete that fails to reach the backend shows that", async () => {
  openShop("/dashboard/photos", {
    extraPhotos: { [PUFFS.id]: [FIRST] },
    unreachable: `/api/v1/products/${PUFFS.id}/photos/${FIRST.id}/`,
  });
  await pickPuffs();

  fireEvent.click(await screen.findByRole("button", { name: "Delete" }));

  expect(await screen.findByText("Failed to fetch")).toBeVisible();
});

test("moving the second photo earlier swaps it with the first, leaving a third untouched", async () => {
  const third: ProductPhoto = {
    id: "0199b000-0000-7000-9300-000000000003",
    photo: "/c.jpg",
    position: 2,
  };
  openShop("/dashboard/photos", { extraPhotos: { [PUFFS.id]: [FIRST, SECOND, third] } });
  await pickPuffs();

  fireEvent.click(at(await screen.findAllByRole("button", { name: "Move earlier" }), 1));

  const extras = () => document.querySelectorAll(".photo-form-extra img");
  await waitFor(() => {
    expect(extras()[0]).toHaveAttribute("src", "/b.jpg");
  });
  expect(extras()[1]).toHaveAttribute("src", "/a.jpg");
  expect(extras()[2]).toHaveAttribute("src", "/c.jpg");
});

test("a server error leaves out any reason", async () => {
  openShop("/dashboard/photos", {
    extraPhotos: { [PUFFS.id]: [] },
    refusal: { status: 500, body: { detail: "Server error" } },
  });
  await pickPuffs();
  const picture = new File(["generated"], "extra.png", { type: "image/png" });

  fireEvent.change(await screen.findByLabelText("Add a photo"), { target: { files: [picture] } });

  expect(await screen.findByText("The change was not saved.")).toBeVisible();
});

test("deleting the middle photo of three closes the gap only after it", async () => {
  const third: ProductPhoto = {
    id: "0199b000-0000-7000-9300-000000000003",
    photo: "/c.jpg",
    position: 2,
  };
  openShop("/dashboard/photos", { extraPhotos: { [PUFFS.id]: [FIRST, SECOND, third] } });
  await pickPuffs();

  fireEvent.click(at(await screen.findAllByRole("button", { name: "Delete" }), 1));

  await waitFor(() => {
    const extras = document.querySelectorAll(".photo-form-extra img");
    expect(extras).toHaveLength(2);
    expect(extras[0]).toHaveAttribute("src", "/a.jpg");
    expect(extras[1]).toHaveAttribute("src", "/c.jpg");
  });
});

test("a product with a main photo shows it", async () => {
  const pictured = { ...PUFFS, photo: "/main.jpg" };
  openShop("/dashboard/photos", {
    products: [pictured],
    extraPhotos: { [pictured.id]: [] },
  });
  fireEvent.change(await screen.findByLabelText("Find a product"), {
    target: { value: "Cheese" },
  });
  fireEvent.click(await screen.findByRole("button", { name: "Cheese puffs (Big)" }));

  expect(await screen.findByAltText("")).toHaveAttribute("src", "/main.jpg");
});

test("a product at the limit cannot add another photo", async () => {
  const seven = Array.from({ length: 7 }, (_, index) => ({
    id: `0199b000-0000-7000-9300-00000000000${String(index)}`,
    photo: `/p${String(index)}.jpg`,
    position: index,
  }));
  openShop("/dashboard/photos", { extraPhotos: { [PUFFS.id]: seven } });
  await pickPuffs();

  expect(await screen.findByLabelText("Add a photo")).toBeDisabled();
  expect(screen.getByText("A product may have at most 7 extra photos.")).toBeVisible();
});
