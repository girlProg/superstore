import { useState } from "react";

import type { BasketLine, MissingItemChoice, Store } from "../api/types";
import {
  addQuantity,
  removeItem,
  removeOne,
  setChoice,
  useBasketItems,
  type BasketItems,
} from "../basket/store";
import { useBasketPricing } from "../basket/useBasketPricing";
import { Link } from "../components/Link";
import { Notice } from "../components/Notice";
import { Price } from "../components/Price";
import { QuantityControl } from "../components/QuantityControl";
import { goBack } from "../router";

const CHOICE_LABEL: Record<MissingItemChoice, string> = {
  swap: "Swap for something similar",
  refund: "Leave it out and refund me",
  ask: "Ask me first",
};

const CHOICES: readonly MissingItemChoice[] = ["swap", "refund", "ask"];

function ChoicePicker({
  name,
  choice,
  onChoose,
}: {
  name: string;
  choice: MissingItemChoice;
  onChoose: (choice: MissingItemChoice) => void;
}) {
  const [open, setOpen] = useState(false);
  if (!open) {
    return (
      <button
        type="button"
        className="choice"
        onClick={() => {
          setOpen(true);
        }}
      >
        {CHOICE_LABEL[choice]}
      </button>
    );
  }
  return (
    <ul className="choice-options" aria-label={`Missing item choice for ${name}`}>
      {CHOICES.map((option) => (
        <li key={option}>
          <button
            type="button"
            onClick={() => {
              onChoose(option);
              setOpen(false);
            }}
          >
            {CHOICE_LABEL[option]}
          </button>
        </li>
      ))}
    </ul>
  );
}

function BasketItem({ line }: { line: BasketLine }) {
  return (
    <li className="basket-item">
      {line.photo === null ? (
        <span className="tile">
          <span className="tile-name">{line.name}</span>
        </span>
      ) : (
        <span className="tile">
          <img src={line.photo} alt={line.name} />
        </span>
      )}
      <div className="basket-item-body">
        <p className="card-name">{line.name}</p>
        <p className="product-price">
          <Price price={line.price} />
        </p>
        <ChoicePicker
          name={line.name}
          choice={line.missing_item_choice}
          onChoose={(choice) => {
            setChoice(line.product, choice);
          }}
        />
      </div>
      <QuantityControl
        name={line.name}
        quantity={line.quantity}
        onAdd={() => {
          addQuantity(line.product, 1);
        }}
        onRemoveOne={() => {
          removeOne(line.product);
        }}
        onRemove={() => {
          removeItem(line.product);
        }}
      />
    </li>
  );
}

function BasketBody({ items }: { items: BasketItems }) {
  const pricing = useBasketPricing(items);
  if (Object.keys(items).length === 0) {
    return (
      <>
        <p className="notice">Your basket is empty.</p>
        <Link className="main-button add-items" to="/">
          Add items
        </Link>
      </>
    );
  }
  if (pricing.state !== "ready") {
    return <Notice answers={[pricing]} kind="basket" />;
  }
  return (
    <>
      <ul className="basket-list">
        {pricing.data.items.map((line) => (
          <BasketItem key={line.product} line={line} />
        ))}
      </ul>
      <Link className="add-items" to="/">
        Add items
      </Link>
      <p className="subtotal">
        <span>Subtotal</span>
        <Price price={pricing.data.subtotal} />
      </p>
      <div className="add-bar">
        <Link className="main-button" to="/checkout">
          Go to checkout
        </Link>
      </div>
    </>
  );
}

export function BasketScreen({ store }: { store: Store }) {
  const items = useBasketItems();
  return (
    <>
      <div className={`behind band-${store.look.header}`} />
      <main className="sheet basket-sheet">
        <button type="button" className="close" aria-label="Close" onClick={goBack}>
          <span aria-hidden="true">✕</span>
        </button>
        <h1>Basket</h1>
        <BasketBody items={items} />
      </main>
    </>
  );
}
