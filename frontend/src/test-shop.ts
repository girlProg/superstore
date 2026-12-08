// A stand-in for the backend, answering in the shapes its schema declares. All data is made up.
import { render } from "@testing-library/react";
import { createElement } from "react";

import type {
  Banner,
  Category,
  Fulfilment,
  MissingItemChoice,
  Order,
  OfferedSlot,
  Payment,
  PaymentMethod,
  Product,
  ProductPhoto,
  Session,
  Store,
  Week,
} from "./api/types";
import { App } from "./App";

export const SNACKS: Category = {
  id: "0199b000-0000-7000-8000-000000000001",
  name: "Snacks",
  photo: null,
};

export const PUFFS: Product = {
  id: "0199b000-0000-7000-8000-000000000002",
  name: "Cheese puffs",
  size: "Big",
  price: "1700.50",
  photo: null,
  photos: [],
  category: SNACKS.id,
  out_of_stock: false,
};

const day = { opens: "07:00", closes: "22:00" };
export const WEEK: Week = {
  monday: day,
  tuesday: day,
  wednesday: day,
  thursday: day,
  friday: day,
  saturday: day,
  sunday: day,
};

export const STORE: Store = {
  name: "Generated Market",
  address: "1 Generated Road",
  logo: null,
  look: { header: "red" },
  opening_hours: WEEK,
  bank_transfer: {
    bank: "Generated Bank",
    account_name: "Generated Market",
    account_number: "0123456789",
  },
  similar_products: 8,
};

export const STAFF: Session = { is_staff: true, csrf_token: "generated-token" };

export interface Sent {
  address: string;
  token: string | null;
  body: unknown;
}

interface Answers {
  store?: Store;
  categories?: Category[];
  products?: Product[];
  // A product's own page lists every photo it has; a test that cares about more
  // than the main one gives them here, keyed by the product's id.
  photos?: Record<string, string[]>;
  banners?: Banner[];
  // A product's own extra photos in the dashboard, keyed by the product's id.
  extraPhotos?: Record<string, ProductPhoto[]>;
  similar?: Product[];
  session?: Session;
  refusal?: { status: number; body: unknown };
  unreachable?: string;
  slots?: OfferedSlot[];
  checkoutRefusal?: { status: number; body: unknown };
  order?: Order;
}

function reply(body: unknown, status = 200): Promise<Response> {
  return Promise.resolve(new Response(JSON.stringify(body), { status }));
}

function list(
  address: string,
  products: Product[],
  photosOf: (product: Product) => string[],
): Promise<Response> {
  const category = new URL(address, "http://localhost").searchParams.get("category");
  if (category !== null && !/^[0-9a-f-]{36}$/.test(category)) {
    return reply({ category: ["Must be a valid UUID."] }, 400);
  }
  return reply(products.map((product) => ({ ...product, photos: photosOf(product) })));
}

interface SentItem {
  product: string;
  quantity: number;
  missing_item_choice: string;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

function isSentItem(value: unknown): value is SentItem {
  if (!isRecord(value)) return false;
  const { product, quantity, missing_item_choice: choice } = value;
  return typeof product === "string" && typeof quantity === "number" && typeof choice === "string";
}

function sentItems(body: unknown): SentItem[] {
  if (!isRecord(body) || !Array.isArray(body["items"])) return [];
  return body["items"].filter(isSentItem);
}

function isBasketPost(address: string, init?: RequestInit): boolean {
  return address === "/api/v1/basket/" && init?.method === "POST";
}

function jsonBody(init?: RequestInit): unknown {
  return typeof init?.body === "string" ? JSON.parse(init.body) : null;
}

// Prices exactly as the real endpoint does, from the shop's own products, so any
// test can basket a product without writing out its own pricing answer.
function basket(body: unknown, products: Product[]): Promise<Response> {
  const lines = sentItems(body)
    .map((sent) => {
      const product = products.find((each) => each.id === sent.product);
      return product === undefined ? null : { sent, product };
    })
    .filter((line) => line !== null);
  const subtotal = lines.reduce(
    (total, { sent, product }) => total + Number(product.price) * sent.quantity,
    0,
  );
  return reply({
    items: lines.map(({ sent, product }) => ({
      product: product.id,
      name: product.name,
      size: product.size,
      photo: product.photo,
      price: product.price,
      quantity: sent.quantity,
      missing_item_choice: sent.missing_item_choice,
    })),
    subtotal: subtotal.toFixed(2),
  });
}

function isoDate(moment: Date): string {
  const year = moment.getFullYear();
  const month = String(moment.getMonth() + 1).padStart(2, "0");
  const day = String(moment.getDate()).padStart(2, "0");
  return `${String(year)}-${month}-${day}`;
}

/** Generated, not read from a store's own opening hours: this is a stand-in, not FR-05's slot rule. */
function defaultSlots(): OfferedSlot[] {
  const now = new Date();
  const tomorrow = new Date(now);
  tomorrow.setDate(tomorrow.getDate() + 1);
  return [
    { date: isoDate(now), start: "14:00", end: "15:00" },
    { date: isoDate(tomorrow), start: "10:00", end: "11:00" },
  ];
}

function asRecord(value: unknown): Record<string, unknown> {
  return isRecord(value) ? value : {};
}

function asString(value: unknown): string {
  return typeof value === "string" ? value : "";
}

interface SentCheckout {
  items: SentItem[];
  fulfilment: string;
  payment_method: string;
  phone: string;
  email: string;
  address: { street_address: string; area: string; landmark: string };
  delivery_slot: { date: string; start: string };
}

function sentCheckout(body: unknown): SentCheckout {
  const record = asRecord(body);
  const address = asRecord(record["address"]);
  const slot = asRecord(record["delivery_slot"]);
  return {
    items: sentItems(body),
    fulfilment: asString(record["fulfilment"]),
    payment_method: asString(record["payment_method"]),
    phone: asString(record["phone"]),
    email: asString(record["email"]),
    address: {
      street_address: asString(address["street_address"]),
      area: asString(address["area"]),
      landmark: asString(address["landmark"]),
    },
    delivery_slot: { date: asString(slot["date"]), start: asString(slot["start"]) },
  };
}

function fulfilmentOf(value: string): Fulfilment {
  return value === "confirm_first" ? "confirm_first" : "pay_now";
}

function paymentMethodOf(value: string): PaymentMethod {
  return value === "bank_transfer" ? "bank_transfer" : "paystack";
}

function choiceOf(value: string): MissingItemChoice {
  if (value === "refund") return "refund";
  return value === "ask" ? "ask" : "swap";
}

let orderSeq = 0;

function paymentFor(
  status: string,
  data: SentCheckout,
  reference: string,
  id: string,
): Payment | null {
  if (status === "awaiting_confirmation") return null;
  if (data.payment_method === "paystack") {
    return {
      method: "paystack",
      authorization_url: `https://paystack.test/pay/${reference}`,
      reference: id,
    };
  }
  return {
    method: "bank_transfer",
    bank: "Generated Bank",
    account_name: "Generated Market",
    account_number: "0123456789",
    reference,
  };
}

// Builds an order exactly as the real checkout endpoint would, from the shop's own
// products, so a test can place an order without writing out its own order answer.
function buildOrder(body: unknown, products: Product[]): Order {
  const data = sentCheckout(body);
  const lines = data.items
    .map((sent) => {
      const product = products.find((each) => each.id === sent.product);
      return product === undefined ? null : { sent, product };
    })
    .filter((line) => line !== null);
  const subtotal = lines
    .reduce((total, { sent, product }) => total + Number(product.price) * sent.quantity, 0)
    .toFixed(2);
  orderSeq += 1;
  const id = `0199b000-0000-7000-9000-${String(orderSeq).padStart(12, "0")}`;
  const reference = `TEST${String(orderSeq).padStart(2, "0")}`;
  const status = data.fulfilment === "confirm_first" ? "awaiting_confirmation" : "awaiting_payment";
  return {
    id,
    reference,
    status,
    fulfilment: fulfilmentOf(data.fulfilment),
    payment_method: paymentMethodOf(data.payment_method),
    phone: data.phone,
    email: data.email,
    address: data.address,
    delivery_slot: data.delivery_slot,
    subtotal,
    confirmed_total: null,
    items: lines.map(({ sent, product }) => ({
      product: product.id,
      name: product.name,
      size: product.size,
      price: product.price,
      quantity: sent.quantity,
      missing_item_choice: choiceOf(sent.missing_item_choice),
      available: null,
    })),
    payment: paymentFor(status, data, reference, id),
    created_at: "2026-01-01T00:00:00Z",
  };
}

function patchResponse(
  address: string,
  init: RequestInit,
  store: Store,
  answers: Answers,
  sent: Sent[],
): Promise<Response> {
  const headers = new Headers(init.headers);
  sent.push({ address, token: headers.get("X-CSRFToken"), body: init.body });
  const { refusal } = answers;
  return refusal ? reply(refusal.body, refusal.status) : reply(store);
}

function checkoutResponse(
  body: unknown,
  products: Product[],
  answers: Answers,
  orders: Map<string, Order>,
): Promise<Response> {
  const { checkoutRefusal } = answers;
  if (checkoutRefusal) return reply(checkoutRefusal.body, checkoutRefusal.status);
  const order = buildOrder(body, products);
  orders.set(order.id, order);
  return reply(order, 201);
}

function fixedAnswers(store: Store, answers: Answers): Map<string, unknown> {
  return new Map<string, unknown>([
    ["/api/v1/store/", store],
    ["/api/v1/session/", answers.session ?? STAFF],
    ["/api/v1/categories/", answers.categories ?? [SNACKS]],
    [`/api/v1/products/${PUFFS.id}/similar/`, answers.similar ?? []],
    ["/api/v1/delivery-slots/", { slots: answers.slots ?? defaultSlots() }],
  ]);
}

function orderRead(address: string, orders: Map<string, Order>): Promise<Response> | null {
  const orderMatch = /^\/api\/v1\/orders\/([^/]+)\/$/.exec(address);
  if (orderMatch === null) return null;
  const order = orders.get(orderMatch[1] ?? "");
  return order === undefined ? reply({ detail: "Not found." }, 404) : reply(order);
}

function managedRead(
  address: string,
  banners: Banner[],
  photos: Record<string, ProductPhoto[]>,
): Promise<Response> | null {
  if (address === "/api/v1/banners/") return reply(banners);
  const photoListMatch = /^\/api\/v1\/products\/([^/]+)\/photos\/$/.exec(address);
  if (photoListMatch === null) return null;
  const own = photos[photoListMatch[1] ?? ""] ?? [];
  return reply([...own].sort((left, right) => left.position - right.position));
}

function noContent(): Promise<Response> {
  return Promise.resolve(new Response(null, { status: 204 }));
}

function formBody(init?: RequestInit): FormData | null {
  return init?.body instanceof FormData ? init.body : null;
}

function textOf(form: FormData, key: string): string {
  const value = form.get(key);
  return typeof value === "string" ? value : "";
}

function pictureOf(form: FormData, previous: string): string {
  const file = form.get("picture");
  return file instanceof File ? `/media/generated/${file.name}` : previous;
}

interface BannerShop {
  banners: Banner[];
  sent: Sent[];
  answers: Answers;
}

function bannerOf(id: string, form: FormData, previous: Banner | null): Banner {
  const base = previous ?? { id, picture: "", words: "", starts: "", ends: "", position: 0 };
  return {
    id,
    picture: pictureOf(form, base.picture),
    words: textOf(form, "words"),
    starts: textOf(form, "starts"),
    ends: textOf(form, "ends"),
    position: Number(textOf(form, "position") || String(base.position)),
  };
}

let bannerSeq = 0;

function bannerCreated(address: string, init: RequestInit, shop: BannerShop): Promise<Response> {
  const form = formBody(init);
  shop.sent.push({ address, token: new Headers(init.headers).get("X-CSRFToken"), body: form });
  const { refusal } = shop.answers;
  if (refusal) return reply(refusal.body, refusal.status);
  if (form === null) return reply({ detail: "Bad request." }, 400);
  bannerSeq += 1;
  const id = `0199b000-0000-7000-9100-${String(bannerSeq).padStart(12, "0")}`;
  const banner = bannerOf(id, form, null);
  shop.banners.push(banner);
  return reply(banner, 201);
}

function bannerDeleted(
  index: number,
  address: string,
  token: string | null,
  shop: BannerShop,
): Promise<Response> {
  shop.sent.push({ address, token, body: null });
  shop.banners.splice(index, 1);
  return noContent();
}

function bannerPatched(
  index: number,
  id: string,
  address: string,
  init: RequestInit,
  shop: BannerShop,
): Promise<Response> {
  const form = formBody(init);
  shop.sent.push({ address, token: new Headers(init.headers).get("X-CSRFToken"), body: form });
  const { refusal } = shop.answers;
  if (refusal) return reply(refusal.body, refusal.status);
  if (form === null) return reply({ detail: "Bad request." }, 400);
  const updated = bannerOf(id, form, shop.banners[index] ?? null);
  shop.banners[index] = updated;
  return reply(updated);
}

function bannerChanged(
  match: RegExpExecArray,
  address: string,
  init: RequestInit,
  shop: BannerShop,
): Promise<Response> | null {
  const id = match[1] ?? "";
  const index = shop.banners.findIndex((banner) => banner.id === id);
  if (index === -1) return null;
  const token = new Headers(init.headers).get("X-CSRFToken");
  if (init.method === "DELETE") return bannerDeleted(index, address, token, shop);
  if (init.method === "PATCH") return bannerPatched(index, id, address, init, shop);
  return null;
}

function bannerResponse(
  address: string,
  init: RequestInit | undefined,
  shop: BannerShop,
): Promise<Response> | null {
  if (init === undefined) return null;
  if (address === "/api/v1/banners/" && init.method === "POST") {
    return bannerCreated(address, init, shop);
  }
  const match = /^\/api\/v1\/banners\/([^/]+)\/$/.exec(address);
  return match === null ? null : bannerChanged(match, address, init, shop);
}

interface PhotoShop {
  photos: Record<string, ProductPhoto[]>;
  sent: Sent[];
  answers: Answers;
}

let photoSeq = 0;

function photoCreated(
  productId: string,
  address: string,
  init: RequestInit,
  shop: PhotoShop,
): Promise<Response> {
  const form = formBody(init);
  shop.sent.push({ address, token: new Headers(init.headers).get("X-CSRFToken"), body: form });
  const { refusal } = shop.answers;
  if (refusal) return reply(refusal.body, refusal.status);
  if (form === null) return reply({ detail: "Bad request." }, 400);
  const list = shop.photos[productId] ?? [];
  photoSeq += 1;
  const id = `0199b000-0000-7000-9200-${String(photoSeq).padStart(12, "0")}`;
  const file = form.get("photo");
  const picture = file instanceof File ? `/media/generated/${file.name}` : "";
  const created: ProductPhoto = { id, photo: picture, position: list.length };
  shop.photos[productId] = [...list, created];
  return reply(created, 201);
}

function photoDeleted(
  productId: string,
  id: string,
  address: string,
  token: string | null,
  shop: PhotoShop,
): Promise<Response> {
  shop.sent.push({ address, token, body: null });
  const list = shop.photos[productId] ?? [];
  const removed = list.find((photo) => photo.id === id);
  const without = list.filter((photo) => photo.id !== id);
  shop.photos[productId] = without.map((photo) =>
    removed !== undefined && photo.position > removed.position
      ? { ...photo, position: photo.position - 1 }
      : photo,
  );
  return noContent();
}

function swapped(list: ProductPhoto[], index: number, target: number): ProductPhoto[] {
  if (index === -1 || target < 0 || target >= list.length) return list;
  const a = list[index];
  const b = list[target];
  if (a === undefined || b === undefined) return list;
  return list.map((photo) => {
    if (photo.id === a.id) return { ...a, position: b.position };
    if (photo.id === b.id) return { ...b, position: a.position };
    return photo;
  });
}

function photoMoved(
  productId: string,
  id: string,
  address: string,
  init: RequestInit,
  shop: PhotoShop,
): Promise<Response> {
  const body = jsonBody(init);
  const token = new Headers(init.headers).get("X-CSRFToken");
  shop.sent.push({ address, token, body });
  const { refusal } = shop.answers;
  if (refusal) return reply(refusal.body, refusal.status);
  const list = shop.photos[productId] ?? [];
  const direction = isRecord(body) && body["direction"] === "up" ? "up" : "down";
  const index = list.findIndex((photo) => photo.id === id);
  const target = direction === "up" ? index - 1 : index + 1;
  const updated = swapped(list, index, target);
  shop.photos[productId] = updated;
  return reply([...updated].sort((left, right) => left.position - right.position));
}

function photoCreateResponse(
  address: string,
  init: RequestInit,
  shop: PhotoShop,
): Promise<Response> | null {
  const match = /^\/api\/v1\/products\/([^/]+)\/photos\/$/.exec(address);
  if (match === null || init.method !== "POST") return null;
  return photoCreated(match[1] ?? "", address, init, shop);
}

function photoMoveResponse(
  address: string,
  init: RequestInit,
  shop: PhotoShop,
): Promise<Response> | null {
  const match = /^\/api\/v1\/products\/([^/]+)\/photos\/([^/]+)\/move\/$/.exec(address);
  if (match === null || init.method !== "PATCH") return null;
  return photoMoved(match[1] ?? "", match[2] ?? "", address, init, shop);
}

function photoDeleteResponse(
  address: string,
  init: RequestInit,
  shop: PhotoShop,
): Promise<Response> | null {
  const match = /^\/api\/v1\/products\/([^/]+)\/photos\/([^/]+)\/$/.exec(address);
  if (match === null || init.method !== "DELETE") return null;
  const token = new Headers(init.headers).get("X-CSRFToken");
  return photoDeleted(match[1] ?? "", match[2] ?? "", address, token, shop);
}

function photoResponse(
  address: string,
  init: RequestInit | undefined,
  shop: PhotoShop,
): Promise<Response> | null {
  if (init === undefined) return null;
  return (
    photoCreateResponse(address, init, shop) ??
    photoMoveResponse(address, init, shop) ??
    photoDeleteResponse(address, init, shop)
  );
}

function postedAddress(
  address: string,
  init: RequestInit | undefined,
  shop: { products: Product[]; answers: Answers; orders: Map<string, Order>; sent: Sent[] },
): Promise<Response> | null {
  if (isBasketPost(address, init)) {
    const body = jsonBody(init);
    shop.sent.push({ address, token: null, body });
    return basket(body, shop.products);
  }
  if (address === "/api/v1/checkout/" && init?.method === "POST") {
    const body = jsonBody(init);
    shop.sent.push({ address, token: null, body });
    return checkoutResponse(body, shop.products, shop.answers, shop.orders);
  }
  return null;
}

export function openShop(at: string, answers: Answers = {}): Sent[] {
  const sent: Sent[] = [];
  const store = answers.store ?? STORE;
  const products = answers.products ?? [PUFFS];

  const orders = new Map<string, Order>();
  if (answers.order !== undefined) orders.set(answers.order.id, answers.order);

  const banners = [...(answers.banners ?? [])];
  const photos: Record<string, ProductPhoto[]> = { ...(answers.extraPhotos ?? {}) };

  const fixed = fixedAnswers(store, answers);

  const photosOf = (product: Product): string[] =>
    answers.photos?.[product.id] ?? (product.photo === null ? [] : [product.photo]);

  const read = (address: string): Promise<Response> => {
    const managed = managedRead(address, banners, photos);
    if (managed !== null) return managed;
    if (fixed.has(address)) return reply(fixed.get(address));
    // A product's own page answers from `products`, so a test that changes a product
    // (out of stock, say) sees that change there too, not only in a list.
    const detail = products.find((product) => address === `/api/v1/products/${product.id}/`);
    if (detail !== undefined) {
      return reply({ ...detail, photos: photosOf(detail) });
    }
    if (address === "/api/v1/products/" || address.startsWith("/api/v1/products/?")) {
      return list(address, products, photosOf);
    }
    return orderRead(address, orders) ?? reply({ detail: "Not found." }, 404);
  };

  vi.stubGlobal("fetch", (address: string, init?: RequestInit) => {
    // What a browser's fetch does when the connection is lost.
    if (address === answers.unreachable) return Promise.reject(new TypeError("Failed to fetch"));
    const posted = postedAddress(address, init, { products, answers, orders, sent });
    if (posted !== null) return posted;
    const banner = bannerResponse(address, init, { banners, sent, answers });
    if (banner !== null) return banner;
    const photo = photoResponse(address, init, { photos, sent, answers });
    if (photo !== null) return photo;
    if (init?.method !== "PATCH") return read(address);
    return patchResponse(address, init, store, answers, sent);
  });
  vi.stubGlobal("scrollTo", () => undefined);
  window.history.replaceState(null, "", at);
  render(createElement(App));
  return sent;
}
