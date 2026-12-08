// FR-05: checkout, the Go to checkout button, and the order page.
import { cleanup, fireEvent, screen, waitFor } from "@testing-library/react";

import type { Order } from "./api/types";
import { clearBasketForTests } from "./basket/store";
import { openShop, PUFFS } from "./test-shop";

const ORDER: Order = {
  id: "0199b000-0000-7000-9000-000000000099",
  reference: "ABC123",
  status: "awaiting_payment",
  fulfilment: "pay_now",
  payment_method: "bank_transfer",
  phone: "0800000000",
  email: "",
  address: { street_address: "1 Market Road", area: "Wuse", landmark: "" },
  delivery_slot: { date: "2026-12-09", start: "14:00" },
  subtotal: "1700.50",
  confirmed_total: null,
  items: [
    {
      product: PUFFS.id,
      name: PUFFS.name,
      size: PUFFS.size,
      price: PUFFS.price,
      quantity: 1,
      missing_item_choice: "swap",
      available: null,
    },
  ],
  payment: {
    method: "bank_transfer",
    bank: "Generated Bank",
    account_name: "Generated Market",
    account_number: "0123456789",
    reference: "ABC123",
  },
  created_at: "2026-12-08T00:00:00Z",
};

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  clearBasketForTests();
});

async function addPuffsAndGoToCheckout(): Promise<void> {
  fireEvent.click(screen.getByRole("button", { name: "Add Cheese puffs" }));
  fireEvent.click(await screen.findByRole("link", { name: /View basket/ }));
  fireEvent.click(await screen.findByRole("link", { name: "Go to checkout" }));
}

async function fillAddressAndPhone(): Promise<void> {
  await screen.findByRole("heading", { name: "Checkout" });
  fireEvent.change(screen.getByLabelText("Street address"), {
    target: { value: "1 Market Road" },
  });
  fireEvent.change(screen.getByLabelText("Area"), { target: { value: "Wuse" } });
  fireEvent.change(screen.getByLabelText("Phone number"), { target: { value: "0800000000" } });
}

async function chooseFirstSlot(): Promise<void> {
  const slot = (await screen.findAllByRole("button", { name: /^\d{2}:\d{2}/ }))[0];
  if (slot === undefined) throw new Error("No delivery slot button was offered.");
  fireEvent.click(slot);
}

async function placeAConfirmFirstOrder(): Promise<void> {
  await fillAddressAndPhone();
  await chooseFirstSlot();
  fireEvent.click(screen.getByRole("radio", { name: /Confirm first/ }));
  fireEvent.change(screen.getByLabelText("Email"), {
    target: { value: "shopper@example.com" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Place order" }));
}

test("the basket's Go to checkout button opens the checkout screen", async () => {
  openShop("/", { products: [PUFFS] });
  await screen.findByRole("button", { name: "Add Cheese puffs" });
  await addPuffsAndGoToCheckout();

  expect(await screen.findByRole("heading", { name: "Checkout" })).toBeVisible();
});

test("an empty basket sends the shopper back to the shop instead of a checkout form", async () => {
  openShop("/checkout");

  expect(await screen.findByText("Your basket is empty.")).toBeVisible();
  expect(screen.getByRole("link", { name: "Add items" })).toBeVisible();
});

test("Place order is disabled until the address, phone and a delivery slot are given", async () => {
  openShop("/", { products: [PUFFS] });
  await screen.findByRole("button", { name: "Add Cheese puffs" });
  await addPuffsAndGoToCheckout();
  await fillAddressAndPhone();

  expect(screen.getByRole("button", { name: "Place order" })).toBeDisabled();

  await chooseFirstSlot();

  expect(screen.getByRole("button", { name: "Place order" })).toBeEnabled();
});

test("Confirm first needs an email address, which Pay now does not ask for", async () => {
  openShop("/", { products: [PUFFS] });
  await screen.findByRole("button", { name: "Add Cheese puffs" });
  await addPuffsAndGoToCheckout();
  await fillAddressAndPhone();
  await chooseFirstSlot();

  expect(screen.queryByLabelText("Email")).not.toBeInTheDocument();

  fireEvent.click(screen.getByRole("radio", { name: /Confirm first/ }));

  expect(screen.getByRole("button", { name: "Place order" })).toBeEnabled();
  expect(screen.getByLabelText("Email")).toBeVisible();
});

test("placing a Confirm first order with no email shows the store's refusal", async () => {
  openShop("/", {
    products: [PUFFS],
    checkoutRefusal: { status: 400, body: { email: ["An email address is needed."] } },
  });
  await screen.findByRole("button", { name: "Add Cheese puffs" });
  await addPuffsAndGoToCheckout();
  await fillAddressAndPhone();
  await chooseFirstSlot();
  fireEvent.click(screen.getByRole("radio", { name: /Confirm first/ }));

  fireEvent.click(screen.getByRole("button", { name: "Place order" }));

  expect(await screen.findByRole("status")).toHaveTextContent(/email/i);
});

test("placing a Pay now order by Paystack empties the basket, on its way out to pay", async () => {
  openShop("/", { products: [PUFFS] });
  await screen.findByRole("button", { name: "Add Cheese puffs" });
  await addPuffsAndGoToCheckout();
  await fillAddressAndPhone();
  await chooseFirstSlot();

  fireEvent.click(screen.getByRole("button", { name: "Place order" }));

  await waitFor(() => {
    expect(window.localStorage.getItem("superstore.basket")).toBe("{}");
  });
});

test("placing a Confirm first order goes to the order's own page", async () => {
  openShop("/", { products: [PUFFS] });
  await screen.findByRole("button", { name: "Add Cheese puffs" });
  await addPuffsAndGoToCheckout();
  await placeAConfirmFirstOrder();

  expect(await screen.findByText("Awaiting confirmation")).toBeVisible();
  await waitFor(() => {
    expect(window.location.pathname).toMatch(/^\/orders\//);
  });
});

test("a placed order empties the basket", async () => {
  openShop("/", { products: [PUFFS] });
  await screen.findByRole("button", { name: "Add Cheese puffs" });
  await addPuffsAndGoToCheckout();
  await placeAConfirmFirstOrder();
  await screen.findByText("Awaiting confirmation");

  window.history.pushState(null, "", "/");
  window.dispatchEvent(new PopStateEvent("popstate"));

  await screen.findByRole("button", { name: "Add Cheese puffs" });
  expect(screen.queryByRole("link", { name: /View basket/ })).not.toBeInTheDocument();
});

test("an order the server refuses shows the reason instead of moving on", async () => {
  openShop("/", {
    products: [PUFFS],
    checkoutRefusal: {
      status: 400,
      body: { delivery_slot: ["This delivery slot is not currently offered."] },
    },
  });
  await screen.findByRole("button", { name: "Add Cheese puffs" });
  await addPuffsAndGoToCheckout();
  await fillAddressAndPhone();
  await chooseFirstSlot();
  fireEvent.click(screen.getByRole("radio", { name: /Bank transfer/ }));

  fireEvent.click(screen.getByRole("button", { name: "Place order" }));

  expect(await screen.findByText(/This delivery slot is not currently offered\./)).toBeVisible();
  expect(window.location.pathname).toBe("/checkout");
});

test("the order page shows the status, items, address and a bank transfer's details", async () => {
  openShop(`/orders/${ORDER.id}`, { order: ORDER });

  expect(await screen.findByRole("heading", { name: "Order ABC123" })).toBeVisible();
  expect(screen.getByText("Awaiting payment")).toBeVisible();
  const puffsRow = screen
    .getAllByRole("listitem")
    .find((item) => item.textContent.includes(PUFFS.name));
  expect(puffsRow).not.toBeUndefined();
  expect(puffsRow).toHaveTextContent("1,700.50");
  expect(screen.getByText("1 Market Road")).toBeVisible();
  expect(screen.getByText("Generated Bank")).toBeVisible();
  expect(screen.getByText("0123456789")).toBeVisible();
});

test("a paid order says so, instead of asking to pay again", async () => {
  const order: Order = { ...ORDER, status: "paid" };
  openShop(`/orders/${order.id}`, { order });

  await screen.findByRole("heading", { name: "Order ABC123" });
  expect(screen.getByText("Paid.")).toBeVisible();
});

test("an order still being checked has no payment to show yet", async () => {
  const order: Order = { ...ORDER, status: "awaiting_confirmation", payment: null };
  openShop(`/orders/${order.id}`, { order });

  await screen.findByRole("heading", { name: "Order ABC123" });
  expect(screen.getByText(/The store is checking your order/)).toBeVisible();
});

test("an unpaid Paystack order offers its own pay link", async () => {
  const order: Order = {
    ...ORDER,
    payment_method: "paystack",
    payment: {
      method: "paystack",
      authorization_url: "https://paystack.test/pay/ABC123",
      reference: ORDER.id,
    },
  };
  openShop(`/orders/${order.id}`, { order });

  await screen.findByRole("heading", { name: "Order ABC123" });
  expect(screen.getByRole("link", { name: "Continue to Paystack" })).toHaveAttribute(
    "href",
    "https://paystack.test/pay/ABC123",
  );
});

test("an item the store marked missing shows as not available", async () => {
  const [item] = ORDER.items;
  if (item === undefined) throw new Error("ORDER has no items to adapt.");
  const order: Order = { ...ORDER, items: [{ ...item, available: false }] };
  openShop(`/orders/${order.id}`, { order });

  await screen.findByRole("heading", { name: "Order ABC123" });
  expect(screen.getByText("Not available")).toBeVisible();
});

test("an order that could not be found says so", async () => {
  openShop("/orders/0199b000-0000-7000-9000-000000000000");

  expect(await screen.findByText("This order could not be found.")).toBeVisible();
});

test("payment method can be switched to bank transfer and back to Paystack", async () => {
  openShop("/", { products: [PUFFS] });
  await screen.findByRole("button", { name: "Add Cheese puffs" });
  await addPuffsAndGoToCheckout();
  await screen.findByRole("heading", { name: "Checkout" });

  fireEvent.click(screen.getByRole("radio", { name: /Bank transfer/ }));
  expect(screen.getByRole("radio", { name: /Bank transfer/ })).toBeChecked();

  fireEvent.click(screen.getByRole("radio", { name: /Paystack/ }));
  expect(screen.getByRole("radio", { name: /Paystack/ })).toBeChecked();
});

test("bank transfer is not offered until the store has set its details", async () => {
  openShop("/", {
    products: [PUFFS],
    store: {
      name: "Generated Market",
      address: "1 Generated Road",
      logo: null,
      look: { header: "red" },
      opening_hours: null,
      bank_transfer: { bank: "", account_name: "", account_number: "" },
      similar_products: 8,
    },
  });
  await screen.findByRole("button", { name: "Add Cheese puffs" });
  await addPuffsAndGoToCheckout();
  await screen.findByRole("heading", { name: "Checkout" });

  expect(screen.queryByRole("radio", { name: /Bank transfer/ })).not.toBeInTheDocument();
  expect(screen.getByRole("radio", { name: /Paystack/ })).toBeChecked();
});

test("a landmark or directions line can be given, though it is not required", async () => {
  openShop("/", { products: [PUFFS] });
  await screen.findByRole("button", { name: "Add Cheese puffs" });
  await addPuffsAndGoToCheckout();
  await screen.findByRole("heading", { name: "Checkout" });

  fireEvent.change(screen.getByLabelText("Landmark or directions"), {
    target: { value: "Opposite the blue gate" },
  });

  expect(screen.getByLabelText("Landmark or directions")).toHaveValue("Opposite the blue gate");
});
