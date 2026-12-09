import { errorSentences, post, RequestFailed } from "../api/client";
import type { CheckoutInput, Order } from "../api/types";

export function placeOrder(input: CheckoutInput): Promise<Order> {
  return post<Order>("/api/v1/checkout/", input);
}

export function whyNotPlaced(error: unknown): string {
  if (!(error instanceof RequestFailed)) {
    return error instanceof Error ? error.message : "The order could not be placed.";
  }
  // 400: the order itself was wrong; 502: Paystack could not start the payment.
  const explained = error.status === 400 || error.status === 502;
  const reasons = explained ? errorSentences(error.body).join(" ") : "";
  return `The order could not be placed. ${reasons}`.trim();
}
