import { errorSentences, post, RequestFailed } from "../api/client";
import type { CheckoutInput, Order } from "../api/types";

export function placeOrder(input: CheckoutInput): Promise<Order> {
  return post<Order>("/api/v1/checkout/", input);
}

/** Where a placed order sends the shopper outside the app: Paystack itself, or nowhere. */
export function externalRedirect(order: Order): string | null {
  const { payment } = order;
  if (payment !== null && payment.method === "paystack" && payment.authorization_url !== "") {
    return payment.authorization_url;
  }
  return null;
}

export function whyNotPlaced(error: unknown): string {
  if (!(error instanceof RequestFailed)) {
    return error instanceof Error ? error.message : "The order could not be placed.";
  }
  const reasons = error.status === 400 ? errorSentences(error.body).join(" ") : "";
  return `The order could not be placed. ${reasons}`.trim();
}
