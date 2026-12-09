import { RequestFailed } from "../api/client";
import { whyNotPlaced } from "./api";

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

test("a payment provider failure reads out the server's reason", () => {
  const error = new RequestFailed(502, { detail: "Paystack could not start the payment." });
  expect(whyNotPlaced(error)).toBe(
    "The order could not be placed. Paystack could not start the payment.",
  );
});

test("a connection failure gives its own message", () => {
  expect(whyNotPlaced(new TypeError("Failed to fetch"))).toBe("Failed to fetch");
});

test("anything else thrown gets a generic message", () => {
  expect(whyNotPlaced("nope")).toBe("The order could not be placed.");
});
