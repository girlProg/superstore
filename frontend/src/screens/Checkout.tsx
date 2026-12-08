import type { SyntheticEvent } from "react";
import { useState } from "react";

import type {
  CheckoutInput,
  DeliverySlotsResponse,
  Fulfilment,
  Order,
  PaymentMethod,
  Store,
} from "../api/types";
import { useRead } from "../api/useRead";
import { clearBasket, useBasketItems, type BasketItems } from "../basket/store";
import { toRequestItems, useBasketPricing, type PricingAnswer } from "../basket/useBasketPricing";
import { externalRedirect, placeOrder, whyNotPlaced } from "../checkout/api";
import { groupSlots } from "../checkout/slots";
import { Link } from "../components/Link";
import { Notice } from "../components/Notice";
import { Price } from "../components/Price";
import { clock } from "../format";
import { goBack, navigate } from "../router";

interface FormState {
  streetAddress: string;
  area: string;
  landmark: string;
  phone: string;
  email: string;
  fulfilment: Fulfilment;
  paymentMethod: PaymentMethod;
  slotKey: string | null;
}

const EMPTY_FORM: FormState = {
  streetAddress: "",
  area: "",
  landmark: "",
  phone: "",
  email: "",
  fulfilment: "pay_now",
  paymentMethod: "paystack",
  slotKey: null,
};

function slotKeyOf(date: string, start: string): string {
  return `${date} ${start}`;
}

type Outcome = { state: "editing" | "placing" } | { state: "told"; words: string };

function SlotPicker({
  address,
  slotKey,
  onChoose,
}: {
  address: string;
  slotKey: string | null;
  onChoose: (date: string, start: string) => void;
}) {
  const answer = useRead<DeliverySlotsResponse>(address);
  if (answer.state !== "ready") {
    return <Notice answers={[answer]} />;
  }
  const groups = groupSlots(answer.data.slots, new Date());
  if (groups.length === 0) {
    return <p className="notice">No delivery slot is offered right now.</p>;
  }
  return (
    <div className="slots">
      {groups.map((group) => (
        <div key={group.date}>
          <p className="slot-day">{group.label}</p>
          <div className="slot-row">
            {group.slots.map((slot) => {
              const key = slotKeyOf(slot.date, slot.start);
              return (
                <button
                  key={key}
                  type="button"
                  className="slot"
                  aria-pressed={slotKey === key}
                  onClick={() => {
                    onChoose(slot.date, slot.start);
                  }}
                >
                  {clock(slot.start)}–{clock(slot.end)}
                </button>
              );
            })}
          </div>
        </div>
      ))}
    </div>
  );
}

function FulfilmentFields({
  fulfilment,
  onChoose,
}: {
  fulfilment: Fulfilment;
  onChoose: (fulfilment: Fulfilment) => void;
}) {
  return (
    <fieldset className="group">
      <legend>How to finish</legend>
      <label className="option">
        <input
          type="radio"
          name="fulfilment"
          checked={fulfilment === "pay_now"}
          onChange={() => {
            onChoose("pay_now");
          }}
        />
        <span className="option-title">Pay now</span>
        <span className="option-hint">
          Pay the basket total now; missing items are swapped, refunded or left to ask, as chosen in
          the basket.
        </span>
      </label>
      <label className="option">
        <input
          type="radio"
          name="fulfilment"
          checked={fulfilment === "confirm_first"}
          onChange={() => {
            onChoose("confirm_first");
          }}
        />
        <span className="option-title">Confirm first</span>
        <span className="option-hint">
          The store checks every item first, then emails the confirmed total to pay.
        </span>
      </label>
    </fieldset>
  );
}

function PaymentFields({
  paymentMethod,
  onChoose,
}: {
  paymentMethod: PaymentMethod;
  onChoose: (paymentMethod: PaymentMethod) => void;
}) {
  return (
    <fieldset className="group">
      <legend>How to pay</legend>
      <label className="option">
        <input
          type="radio"
          name="payment_method"
          checked={paymentMethod === "paystack"}
          onChange={() => {
            onChoose("paystack");
          }}
        />
        <span className="option-title">Paystack</span>
        <span className="option-hint">Card, bank transfer or USSD.</span>
      </label>
      <label className="option">
        <input
          type="radio"
          name="payment_method"
          checked={paymentMethod === "bank_transfer"}
          onChange={() => {
            onChoose("bank_transfer");
          }}
        />
        <span className="option-title">Bank transfer</span>
        <span className="option-hint">
          Transfer to the store's account and staff mark it received.
        </span>
      </label>
    </fieldset>
  );
}

function isReady(form: FormState): boolean {
  if (form.streetAddress.trim() === "" || form.area.trim() === "") return false;
  if (form.phone.trim() === "" || form.slotKey === null) return false;
  return form.fulfilment !== "confirm_first" || form.email.trim() !== "";
}

function toCheckoutInput(form: FormState, items: BasketItems): CheckoutInput | null {
  if (form.slotKey === null) return null;
  const [date = "", start = ""] = form.slotKey.split(" ");
  return {
    items: toRequestItems(items),
    fulfilment: form.fulfilment,
    payment_method: form.paymentMethod,
    phone: form.phone,
    ...(form.email.trim() === "" ? {} : { email: form.email }),
    address: { street_address: form.streetAddress, area: form.area, landmark: form.landmark },
    delivery_slot: { date, start },
  };
}

/** Where a placed order sends the shopper next: Paystack itself, or its own page. */
function afterPlaced(order: Order): void {
  clearBasket();
  const external = externalRedirect(order);
  if (external !== null) {
    window.location.assign(external);
    return;
  }
  navigate(`/orders/${order.id}`);
}

function EmailField({ form, onChange }: { form: FormState; onChange: (email: string) => void }) {
  if (form.fulfilment !== "confirm_first") return null;
  return (
    <label>
      Email address
      <input
        type="email"
        value={form.email}
        onChange={(event) => {
          onChange(event.target.value);
        }}
      />
    </label>
  );
}

function BankDetailsHint({ store, paymentMethod }: { store: Store; paymentMethod: PaymentMethod }) {
  if (paymentMethod !== "bank_transfer" || store.bank_transfer.bank !== "") return null;
  return <p className="hint">The store has not set its bank details yet.</p>;
}

function OrderSummaryRow({ pricing }: { pricing: PricingAnswer }) {
  if (pricing.state !== "ready") return null;
  return (
    <Link className="summary-row" to="/basket">
      <span className="summary-words">
        <span className="summary-title">Order summary</span>
        <span className="summary-items">{pricing.data.items.length} item(s)</span>
      </span>
      <Price price={pricing.data.subtotal} />
    </Link>
  );
}

function CheckoutForm({ store }: { store: Store }) {
  const items = useBasketItems();
  const pricing = useBasketPricing(items);
  const [form, setForm] = useState<FormState>(EMPTY_FORM);
  const [outcome, setOutcome] = useState<Outcome>({ state: "editing" });

  const change = (part: Partial<FormState>) => {
    setForm((current) => ({ ...current, ...part }));
  };

  const ready = isReady(form);

  const submit = (event: SyntheticEvent) => {
    event.preventDefault();
    const input = ready ? toCheckoutInput(form, items) : null;
    if (input === null) return;
    setOutcome({ state: "placing" });
    placeOrder(input).then(afterPlaced, (error: unknown) => {
      setOutcome({ state: "told", words: whyNotPlaced(error) });
    });
  };

  return (
    <form className="form" onSubmit={submit}>
      <fieldset className="group">
        <legend>Delivery address</legend>
        <label>
          Street address
          <input
            value={form.streetAddress}
            maxLength={255}
            onChange={(event) => {
              change({ streetAddress: event.target.value });
            }}
          />
        </label>
        <label>
          Area
          <input
            value={form.area}
            maxLength={100}
            onChange={(event) => {
              change({ area: event.target.value });
            }}
          />
        </label>
        <label>
          Landmark or directions (optional)
          <input
            value={form.landmark}
            maxLength={255}
            onChange={(event) => {
              change({ landmark: event.target.value });
            }}
          />
        </label>
      </fieldset>
      <label>
        Phone number
        <input
          type="tel"
          value={form.phone}
          maxLength={20}
          onChange={(event) => {
            change({ phone: event.target.value });
          }}
        />
      </label>
      <fieldset className="group">
        <legend>Delivery time</legend>
        <SlotPicker
          address="/api/v1/delivery-slots/"
          slotKey={form.slotKey}
          onChoose={(date, start) => {
            change({ slotKey: slotKeyOf(date, start) });
          }}
        />
      </fieldset>
      <FulfilmentFields
        fulfilment={form.fulfilment}
        onChoose={(fulfilment) => {
          change({ fulfilment });
        }}
      />
      <EmailField
        form={form}
        onChange={(email) => {
          change({ email });
        }}
      />
      <PaymentFields
        paymentMethod={form.paymentMethod}
        onChoose={(paymentMethod) => {
          change({ paymentMethod });
        }}
      />
      <BankDetailsHint store={store} paymentMethod={form.paymentMethod} />
      <OrderSummaryRow pricing={pricing} />
      <p className="told" role="status">
        {outcome.state === "told" ? outcome.words : ""}
      </p>
      <div className="add-bar">
        <button
          type="submit"
          className="main-button"
          disabled={!ready || outcome.state === "placing"}
        >
          Place order
        </button>
      </div>
    </form>
  );
}

export function CheckoutScreen({ store }: { store: Store }) {
  const items = useBasketItems();
  return (
    <>
      <div className={`behind band-${store.look.header}`} />
      <main className="sheet checkout-sheet">
        <button type="button" className="close" aria-label="Close" onClick={goBack}>
          <span aria-hidden="true">✕</span>
        </button>
        <h1>Checkout</h1>
        {Object.keys(items).length === 0 ? (
          <>
            <p className="notice">Your basket is empty.</p>
            <Link className="main-button add-items" to="/">
              Add items
            </Link>
          </>
        ) : (
          <CheckoutForm store={store} />
        )}
      </main>
    </>
  );
}
