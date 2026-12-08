import type { components } from "./schema";

// The generator marks a field optional when a request may leave it out; every
// answer carries all of them.
export type Category = Required<Omit<components["schemas"]["Category"], "position">> &
  Pick<components["schemas"]["Category"], "position">;
export type Group = components["schemas"]["Group"];
export type Product = Required<components["schemas"]["Product"]>;
export type Store = Required<components["schemas"]["Store"]>;
export type Session = components["schemas"]["Session"];
export type Week = components["schemas"]["Week"];
export type Day = keyof Week;
export type HeaderColour = components["schemas"]["HeaderEnum"];
export type MissingItemChoice = components["schemas"]["MissingItemChoiceEnum"];
export type BasketItemInput = components["schemas"]["BasketItemInput"];
export type BasketLine = components["schemas"]["BasketLine"];
export type Basket = components["schemas"]["Basket"];
export type Banner = Required<components["schemas"]["Banner"]>;
export type ProductPhoto = Required<components["schemas"]["ProductPhoto"]>;
export type Fulfilment = components["schemas"]["FulfilmentEnum"];
export type PaymentMethod = components["schemas"]["PaymentMethodEnum"];
export type OrderStatus = components["schemas"]["StatusEnum"];
export type BankTransfer = components["schemas"]["BankTransfer"];
export type OfferedSlot = components["schemas"]["OfferedSlot"];
export type DeliverySlotsResponse = components["schemas"]["DeliverySlotsResponse"];

export interface Address {
  street_address: string;
  area: string;
  landmark: string;
}

/** The slot as checkout sends it: no `end`, which only the offered list carries. */
export interface ChosenSlot {
  date: string;
  start: string;
}

export interface CheckoutItemInput {
  product: string;
  quantity: number;
  missing_item_choice: MissingItemChoice;
}

export interface CheckoutInput {
  items: CheckoutItemInput[];
  fulfilment: Fulfilment;
  payment_method: PaymentMethod;
  phone: string;
  email?: string;
  address: Address;
  delivery_slot: ChosenSlot;
}

export interface OrderItemLine {
  product: string;
  name: string;
  size: string;
  price: string;
  quantity: number;
  missing_item_choice: MissingItemChoice;
  available: boolean | null;
}

export interface PaystackPayment {
  method: "paystack";
  authorization_url: string;
  reference: string;
}

export interface BankTransferPayment {
  method: "bank_transfer";
  bank: string;
  account_name: string;
  account_number: string;
  reference: string;
}

export type Payment = PaystackPayment | BankTransferPayment;

/** An order as its own private page, the checkout response and the dashboard show it. */
export interface Order {
  id: string;
  reference: string;
  status: OrderStatus;
  fulfilment: Fulfilment;
  payment_method: PaymentMethod;
  phone: string;
  email: string;
  address: Address;
  delivery_slot: ChosenSlot;
  subtotal: string;
  confirmed_total: string | null;
  items: OrderItemLine[];
  payment: Payment | null;
  created_at: string;
}
