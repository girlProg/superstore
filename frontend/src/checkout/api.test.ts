import { RequestFailed } from "../api/client";
import type { Order } from "../api/types";
import { externalRedirect, whyNotPlaced } from "./api";

const BASE: Order = {
  id: "0199b000-0000-7000-9000-000000000001",
  reference: "ABC123",
  status: "awaiting_payment",
  fulfilment: "pay_now",
  payment_method: "paystack",
  phone: "0800000000",
  email: "",
  address: { street_address: "1 Market Road", area: "Wuse", landmark: "" },
  delivery_slot: { date: "2026-12-09", start: "14:00" },
  subtotal: "1700.50",
  confirmed_total: null,
  items: [],
  payment: null,
  created_at: "2026-12-08T00:00:00Z",
};

test("a Pay now Paystack order redirects to its authorization URL", () => {
  const order: Order = {
    ...BASE,
    payment: {
      method: "paystack",
      authorization_url: "https://paystack.test/pay/ABC123",
      reference: BASE.id,
    },
  };
  expect(externalRedirect(order)).toBe("https://paystack.test/pay/ABC123");
});

test("a bank transfer order has no external redirect", () => {
  const order: Order = {
    ...BASE,
    payment_method: "bank_transfer",
    payment: {
      method: "bank_transfer",
      bank: "Generated Bank",
      account_name: "Generated Market",
      account_number: "0123456789",
      reference: "ABC123",
    },
  };
  expect(externalRedirect(order)).toBeNull();
});

test("an order still awaiting confirmation has no payment to redirect to", () => {
  const order: Order = { ...BASE, status: "awaiting_confirmation", payment: null };
  expect(externalRedirect(order)).toBeNull();
});

test("a validation refusal reads out the field's own reasons", () => {
  const error = new RequestFailed(400, { delivery_slot: ["This delivery slot is not offered."] });
  expect(whyNotPlaced(error)).toBe(
    "The order could not be placed. This delivery slot is not offered.",
  );
});

test("a refusal that is not a validation error gives no specific reason", () => {
  const error = new RequestFailed(500, { detail: "Server error" });
  expect(whyNotPlaced(error)).toBe("The order could not be placed.");
});

test("a connection failure gives its own message", () => {
  expect(whyNotPlaced(new TypeError("Failed to fetch"))).toBe("Failed to fetch");
});

test("anything else thrown gets a generic message", () => {
  expect(whyNotPlaced("nope")).toBe("The order could not be placed.");
});
