// FR-10 and FR-09: staff change the store in the dashboard, and only staff.
import { cleanup, fireEvent, screen, waitFor } from "@testing-library/react";

import { openShop, STAFF, STORE } from "../test-shop";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const save = () => {
  fireEvent.click(screen.getByRole("button", { name: "Save" }));
};

test("a week with a gap is not sent", async () => {
  const sent = openShop("/dashboard/store");

  fireEvent.change(await screen.findByLabelText("Friday closes"), { target: { value: "" } });
  save();

  expect(
    await screen.findByText("Give an opening and a closing time for every day."),
  ).toBeVisible();
  expect(sent).toEqual([]);
});

test("a new logo goes first, as a file, then the rest, each with the session's token", async () => {
  const sent = openShop("/dashboard/store");
  const picture = new File(["generated"], "logo.png", { type: "image/png" });

  fireEvent.change(await screen.findByLabelText("Logo"), { target: { files: [picture] } });
  save();

  expect(await screen.findByText(/^Saved\./)).toBeVisible();
  expect(sent.map((each) => [each.body instanceof FormData, each.token])).toEqual([
    [true, STAFF.csrf_token],
    [false, STAFF.csrf_token],
  ]);
});

test("removing the logo sends it as empty", async () => {
  const sent = openShop("/dashboard/store", {
    store: { ...STORE, logo: "/media/store/logo.webp" },
  });

  fireEvent.click(await screen.findByLabelText("Remove the current logo"));
  save();

  await waitFor(() => {
    expect(sent).toHaveLength(1);
  });
  expect(sent[0]?.body).toContain('"logo":null');
});

test("a refused change shows the backend's reason", async () => {
  openShop("/dashboard/store", {
    refusal: {
      status: 400,
      body: { name: ["Ensure this field has no more than 100 characters."] },
    },
  });

  fireEvent.click(await screen.findByRole("button", { name: "Save" }));

  expect(await screen.findByRole("status")).toHaveTextContent(
    "The change was not saved. Ensure this field has no more than 100 characters.",
  );
});

test("an ended sign-in is named as the reason", async () => {
  openShop("/dashboard/store", { refusal: { status: 403, body: { detail: "Not signed in." } } });

  fireEvent.click(await screen.findByRole("button", { name: "Save" }));

  expect(await screen.findByText(/Your sign-in has ended/)).toBeVisible();
});

test("the dashboard's front page offers the menu", async () => {
  openShop("/dashboard");

  expect(await screen.findByRole("navigation")).toHaveTextContent("Store settings");
});

test("what staff type is what is sent", async () => {
  const sent = openShop("/dashboard/store", { store: { ...STORE, opening_hours: null } });

  fireEvent.change(await screen.findByLabelText("Store name"), {
    target: { value: "Second Generated Market" },
  });
  fireEvent.change(screen.getByLabelText("Address"), { target: { value: "2 Generated Road" } });
  fireEvent.change(screen.getByLabelText("Header colour"), { target: { value: "white" } });
  fireEvent.change(screen.getByLabelText("Similar products"), { target: { value: "12" } });
  save();

  await waitFor(() => {
    expect(sent).toHaveLength(1);
  });
  expect(sent[0]?.body).toBe(
    JSON.stringify({
      name: "Second Generated Market",
      address: "2 Generated Road",
      look: { header: "white" },
      opening_hours: null,
      similar_products: 12,
      bank_transfer: STORE.bank_transfer,
    }),
  );
});

// FR-05: staff set the account a bank transfer goes to.
test("the bank transfer account is sent as typed", async () => {
  const sent = openShop("/dashboard/store", {
    store: { ...STORE, bank_transfer: { bank: "", account_name: "", account_number: "" } },
  });

  fireEvent.change(await screen.findByLabelText("Bank"), { target: { value: "Generated Bank" } });
  fireEvent.change(screen.getByLabelText("Account name"), { target: { value: "Generated Ltd" } });
  fireEvent.change(screen.getByLabelText("Account number"), { target: { value: "0123456789" } });
  save();

  await waitFor(() => {
    expect(sent).toHaveLength(1);
  });
  expect(sent[0]?.body).toContain(
    '"bank_transfer":{"bank":"Generated Bank","account_name":"Generated Ltd","account_number":"0123456789"}',
  );
});

// FR-15: how many similar products show is a store setting, from 1 to 50.
test("an empty count of similar products is not sent", async () => {
  const sent = openShop("/dashboard/store");

  fireEvent.change(await screen.findByLabelText("Similar products"), { target: { value: "" } });
  save();

  expect(await screen.findByText(/from 1 to 50/)).toBeVisible();
  expect(sent).toEqual([]);
});

test.each(["0", "51", "2.5"])("the browser holds back a count of %s", async (typed) => {
  openShop("/dashboard/store");
  const field = await screen.findByLabelText<HTMLInputElement>("Similar products");

  fireEvent.change(field, { target: { value: typed } });

  expect(field.validity.valid).toBe(false);
});
