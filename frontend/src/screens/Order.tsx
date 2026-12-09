import type { Order, OrderItemLine, OrderStatus, Store } from "../api/types";
import { useRead } from "../api/useRead";
import { Notice } from "../components/Notice";
import { Price } from "../components/Price";
import { clock, niceDate } from "../format";
import { goBack } from "../router";

const STATUS_LABEL: Record<OrderStatus, string> = {
  awaiting_confirmation: "Awaiting confirmation",
  awaiting_payment: "Awaiting payment",
  paid: "Paid",
};

function OrderItemRow({ item }: { item: OrderItemLine }) {
  return (
    <li className="basket-item">
      <div className="basket-item-body">
        <p className="card-name">
          {item.name}
          {item.size !== "" && ` (${item.size})`}
        </p>
        <p className="product-price">
          <Price price={item.price} />
          <span className="summary-items"> × {item.quantity}</span>
        </p>
        {item.available === false && <p className="hint">Not available</p>}
      </div>
    </li>
  );
}

function Payment({ order }: { order: Order }) {
  const { payment } = order;
  if (order.status === "paid") {
    return <p className="told">Paid.</p>;
  }
  if (payment === null) {
    return (
      <p className="notice">
        The store is checking your order. You will be emailed the confirmed total to pay.
      </p>
    );
  }
  if (payment.method === "paystack") {
    return (
      <a className="main-button add-items" href={payment.authorization_url}>
        Continue to Paystack
      </a>
    );
  }
  return (
    <>
      <p className="told">
        Transfer <Price price={order.confirmed_total ?? order.subtotal} /> to this account, with the
        reference, so the store can match it.
      </p>
      <div className="summary-row">
        <span className="summary-words">
          <span className="summary-title">{payment.bank}</span>
          <span className="summary-items">{payment.account_name}</span>
          <span className="summary-items">{payment.account_number}</span>
          <span className="summary-items">Reference: {payment.reference}</span>
        </span>
      </div>
    </>
  );
}

function OrderDetails({ order }: { order: Order }) {
  const total = order.confirmed_total ?? order.subtotal;
  return (
    <>
      <h1>Order {order.reference}</h1>
      <p className="count">{STATUS_LABEL[order.status]}</p>
      <ul className="basket-list">
        {order.items.map((item) => (
          <OrderItemRow key={item.product} item={item} />
        ))}
      </ul>
      <p className="subtotal">
        <span>Total</span>
        <Price price={total} />
      </p>
      <fieldset className="group">
        <legend>Delivery</legend>
        <p className="told">
          {niceDate(order.delivery_slot.date)}, {clock(order.delivery_slot.start)}
        </p>
        <p className="told">{order.address.street_address}</p>
        <p className="told">{order.address.area}</p>
        {order.address.landmark !== "" && <p className="told">{order.address.landmark}</p>}
      </fieldset>
      <fieldset className="group">
        <legend>Payment</legend>
        <Payment order={order} />
      </fieldset>
    </>
  );
}

export function OrderScreen({ store, id }: { store: Store; id: string }) {
  const order = useRead<Order>(`/api/v1/orders/${encodeURIComponent(id)}/`);
  return (
    <>
      <div className={`behind band-${store.look.header}`} />
      <main className="sheet order-sheet">
        <button type="button" className="close" aria-label="Close" onClick={goBack}>
          <span aria-hidden="true">✕</span>
        </button>
        {order.state === "failed" && order.notFound ? (
          <p className="notice">This order could not be found.</p>
        ) : order.state !== "ready" ? (
          <Notice answers={[order]} />
        ) : (
          <OrderDetails order={order.data} />
        )}
      </main>
    </>
  );
}
