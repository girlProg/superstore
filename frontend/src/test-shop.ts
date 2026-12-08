// A stand-in for the backend, answering in the shapes its schema declares. All data is made up.
import { render } from "@testing-library/react";
import { createElement } from "react";

import type {
  ProductPhoto,
  Banner,
  Category,
  Fulfilment,
  Group,
  MissingItemChoice,
  Order,
  OfferedSlot,
  Payment,
  PaymentMethod,
  Product,
  Session,
  Store,
  Week,
} from "./api/types";
import { App } from "./App";

export const SNACKS: Category = {
  id: "0199b000-0000-7000-8000-000000000001",
  name: "Snacks",
  photo: null,
  position: 0,
};

export const PUFFS: Product = {
  id: "0199b000-0000-7000-8000-000000000002",
  name: "Cheese puffs",
  size: "Big",
  price: "1700.50",
  photo: null,
  photos: [],
  category: SNACKS.id,
  group: null,
  out_of_stock: false,
  cut_price: null,
  percent_off: null,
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

export const STAFF: Session = {
  is_staff: true,
  is_signed_in: true,
  csrf_token: "generated-token",
};

export const VISITOR: Session = {
  is_staff: false,
  is_signed_in: false,
  csrf_token: "generated-token",
};

export interface Sent {
  address: string;
  token: string | null;
  body: unknown;
}

interface Answers {
  store?: Store;
  categories?: Category[];
  products?: Product[];
  banners?: Banner[];
  // A product's own page lists every photo it has; a test that cares about more
  // than the main one gives them here, keyed by the product's id.
  photos?: Record<string, string[]>;
  // A product's own extra photos in the dashboard, keyed by the product's id.
  extraPhotos?: Record<string, ProductPhoto[]>;
  groups?: (Group & { category: string })[];
  // The code a customer is sent, checked by the sign-in screen's own mock.
  code?: string;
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

function isAuthPost(address: string, init: RequestInit | undefined, path: string): boolean {
  return address === path && init?.method === "POST";
}

function signIn(body: unknown, expectedCode: string): Promise<Response> {
  const given = isRecord(body) ? body["code"] : undefined;
  if (given !== expectedCode) {
    return reply({ detail: "That code is wrong, expired, or already used." }, 400);
  }
  return reply({ is_staff: false, is_signed_in: true, csrf_token: STAFF.csrf_token });
}

// The sign-in screen's two requests, each recorded as `sent`, or null for
// anything else, left for the caller to answer.
function authResponse(
  address: string,
  init: RequestInit | undefined,
  sent: Sent[],
  code: string,
): Promise<Response> | null {
  if (isAuthPost(address, init, "/api/v1/auth/code/")) {
    sent.push({ address, token: null, body: jsonBody(init) });
    return reply({ detail: "If that address or number has an account, a code was sent." });
  }
  if (isAuthPost(address, init, "/api/v1/auth/sign-in/")) {
    const body = jsonBody(init);
    sent.push({ address, token: null, body });
    return signIn(body, code);
  }
  return null;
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

function categoryPhotoOf(form: FormData, previous: string | null): string | null {
  const file = form.get("photo");
  return file instanceof File ? `/media/generated/${file.name}` : previous;
}

interface CategoryShop {
  categories: Category[];
  sent: Sent[];
  answers: Answers;
}

function categoryOf(id: string, form: FormData, previous: Category | null): Category {
  const base = previous ?? { id, name: "", photo: null, position: 0 };
  return {
    id,
    name: textOf(form, "name"),
    photo: categoryPhotoOf(form, base.photo),
    position: Number(textOf(form, "position") || String(base.position)),
  };
}

let categorySeq = 0;

function categoryCreated(
  address: string,
  init: RequestInit,
  shop: CategoryShop,
): Promise<Response> {
  const form = formBody(init);
  shop.sent.push({ address, token: new Headers(init.headers).get("X-CSRFToken"), body: form });
  const { refusal } = shop.answers;
  if (refusal) return reply(refusal.body, refusal.status);
  if (form === null) return reply({ detail: "Bad request." }, 400);
  categorySeq += 1;
  const id = `0199b000-0000-7000-9400-${String(categorySeq).padStart(12, "0")}`;
  const category = categoryOf(id, form, null);
  shop.categories.push(category);
  return reply(category, 201);
}

function categoryDeleted(
  index: number,
  address: string,
  token: string | null,
  shop: CategoryShop,
): Promise<Response> {
  shop.sent.push({ address, token, body: null });
  shop.categories.splice(index, 1);
  return noContent();
}

function categoryPatched(
  index: number,
  id: string,
  address: string,
  init: RequestInit,
  shop: CategoryShop,
): Promise<Response> {
  const form = formBody(init);
  shop.sent.push({ address, token: new Headers(init.headers).get("X-CSRFToken"), body: form });
  const { refusal } = shop.answers;
  if (refusal) return reply(refusal.body, refusal.status);
  if (form === null) return reply({ detail: "Bad request." }, 400);
  const updated = categoryOf(id, form, shop.categories[index] ?? null);
  shop.categories[index] = updated;
  return reply(updated);
}

function categoryChanged(
  match: RegExpExecArray,
  address: string,
  init: RequestInit,
  shop: CategoryShop,
): Promise<Response> | null {
  const id = match[1] ?? "";
  const index = shop.categories.findIndex((category) => category.id === id);
  if (index === -1) return null;
  const token = new Headers(init.headers).get("X-CSRFToken");
  if (init.method === "DELETE") return categoryDeleted(index, address, token, shop);
  if (init.method === "PATCH") return categoryPatched(index, id, address, init, shop);
  return null;
}

function categoryResponse(
  address: string,
  init: RequestInit | undefined,
  shop: CategoryShop,
): Promise<Response> | null {
  if (init === undefined) return null;
  if (address === "/api/v1/categories/" && init.method === "POST") {
    return categoryCreated(address, init, shop);
  }
  const match = /^\/api\/v1\/categories\/([^/]+)\/$/.exec(address);
  return match === null ? null : categoryChanged(match, address, init, shop);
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

function fixedAnswers(store: unknown, answers: Answers): Map<string, unknown> {
  return new Map<string, unknown>([
    ["/api/v1/store/", store],
    ["/api/v1/session/", answers.session ?? STAFF],
    [`/api/v1/products/${PUFFS.id}/similar/`, answers.similar ?? []],
    ["/api/v1/delivery-slots/", { slots: answers.slots ?? defaultSlots() }],
  ]);
}

function groupsAnswer(
  address: string,
  groups: (Group & { category: string })[],
): Promise<Response> | undefined {
  const match = /^\/api\/v1\/categories\/([^/]+)\/groups\/$/.exec(address);
  if (match === null) return undefined;
  return reply(
    groups.filter((group) => group.category === match[1]).map(({ id, name }) => ({ id, name })),
  );
}

function orderAnswer(address: string, orders: Map<string, Order>): Promise<Response> | undefined {
  const match = /^\/api\/v1\/orders\/([^/]+)\/$/.exec(address);
  if (match === null) return undefined;
  const order = orders.get(match[1] ?? "");
  return order === undefined ? reply({ detail: "Not found." }, 404) : reply(order);
}

function noContent(): Promise<Response> {
  return Promise.resolve(new Response(null, { status: 204 }));
}

function textOf(form: FormData, key: string): string {
  const value = form.get(key);
  return typeof value === "string" ? value : "";
}

function pictureOf(form: FormData, previous: string): string {
  const file = form.get("picture");
  return file instanceof File ? `/media/generated/${file.name}` : previous;
}

function bannerOf(id: string, form: FormData, previous: string): Banner {
  return {
    id,
    picture: pictureOf(form, previous),
    words: textOf(form, "words"),
    starts: textOf(form, "starts"),
    ends: textOf(form, "ends"),
    position: Number(textOf(form, "position")),
  };
}

function formBody(init: RequestInit): FormData | null {
  return init.body instanceof FormData ? init.body : null;
}

let bannerSeq = 0;

interface BannerShop {
  banners: Banner[];
  sent: Sent[];
  answers: Answers;
}

function bannerCreated(
  address: string,
  init: RequestInit,
  shop: BannerShop,
): Promise<Response> | null {
  const form = formBody(init);
  if (address !== "/api/v1/banners/" || init.method !== "POST" || form === null) return null;
  const headers = new Headers(init.headers);
  shop.sent.push({ address, token: headers.get("X-CSRFToken"), body: form });
  const { refusal } = shop.answers;
  if (refusal) return reply(refusal.body, refusal.status);
  bannerSeq += 1;
  const id = `0199b000-0000-7000-a000-${String(bannerSeq).padStart(12, "0")}`;
  shop.banners.push(bannerOf(id, form, ""));
  return reply(shop.banners[shop.banners.length - 1], 201);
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
  init: RequestInit,
  shop: BannerShop,
): Promise<Response> | null {
  const form = formBody(init);
  if (init.method !== "PATCH" || form === null) return null;
  const headers = new Headers(init.headers);
  const address = `/api/v1/banners/${id}/`;
  shop.sent.push({ address, token: headers.get("X-CSRFToken"), body: form });
  const { refusal } = shop.answers;
  if (refusal) return reply(refusal.body, refusal.status);
  const updated = bannerOf(id, form, shop.banners[index]?.picture ?? "");
  shop.banners[index] = updated;
  return reply(updated);
}

function bannerChanged(
  match: RegExpExecArray,
  init: RequestInit,
  shop: BannerShop,
): Promise<Response> | null {
  const id = match[1] ?? "";
  const index = shop.banners.findIndex((each) => each.id === id);
  if (index === -1) return reply({ detail: "Not found." }, 404);
  if (init.method === "DELETE") {
    const token = new Headers(init.headers).get("X-CSRFToken");
    return bannerDeleted(index, match[0], token, shop);
  }
  return bannerPatched(index, id, init, shop);
}

// Staff create, edit and delete banners from the dashboard (FR-11); kept in `shop.banners`,
// which the test's own answer seeded, so a later read sees what was just written.
function bannerResponse(
  address: string,
  init: RequestInit,
  shop: BannerShop,
): Promise<Response> | null {
  const created = bannerCreated(address, init, shop);
  if (created !== null) return created;
  const match = /^\/api\/v1\/banners\/([^/]+)\/$/.exec(address);
  return match === null ? null : bannerChanged(match, init, shop);
}

function photoListRead(
  address: string,
  photos: Record<string, ProductPhoto[]>,
): Promise<Response> | undefined {
  const match = /^\/api\/v1\/products\/([^/]+)\/photos\/$/.exec(address);
  if (match === null) return undefined;
  const own = photos[match[1] ?? ""] ?? [];
  return reply([...own].sort((left, right) => left.position - right.position));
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

type GroupRow = Group & { category: string };

interface GroupShop {
  groups: GroupRow[];
  sent: Sent[];
  answers: Answers;
}

function groupWords(init: RequestInit): string {
  const body = jsonBody(init);
  return isRecord(body) && typeof body["name"] === "string" ? body["name"] : "";
}

let groupSeq = 0;

function groupWrite(address: string, init: RequestInit, shop: GroupShop): Promise<Response> | null {
  const token = new Headers(init.headers).get("X-CSRFToken");
  shop.sent.push({ address, token, body: jsonBody(init) });
  const { refusal } = shop.answers;
  return refusal ? reply(refusal.body, refusal.status) : null;
}

function groupCreated(category: string, address: string, init: RequestInit, shop: GroupShop) {
  const refused = groupWrite(address, init, shop);
  if (refused !== null) return refused;
  groupSeq += 1;
  const id = `0199b000-0000-7000-9500-${String(groupSeq).padStart(12, "0")}`;
  const created: GroupRow = { id, category, name: groupWords(init) };
  shop.groups.push(created);
  return reply({ id, name: created.name }, 201);
}

function groupChanged(id: string, address: string, init: RequestInit, shop: GroupShop) {
  const refused = groupWrite(address, init, shop);
  if (refused !== null) return refused;
  const name = groupWords(init);
  const kept = shop.groups.filter((group) => group.id !== id);
  const renamed = shop.groups.map((group) => (group.id === id ? { ...group, name } : group));
  const next = init.method === "DELETE" ? kept : renamed;
  shop.groups.splice(0, shop.groups.length, ...next);
  return init.method === "DELETE" ? noContent() : reply({ id, name });
}

// Staff add, rename and delete a category's groups from the dashboard (FR-18); kept in
// `shop.groups`, which the test's own answer seeded, so a later read sees what was written.
function groupResponse(
  address: string,
  init: RequestInit | undefined,
  shop: GroupShop,
): Promise<Response> | null {
  if (init === undefined) return null;
  const list = /^\/api\/v1\/categories\/([^/]+)\/groups\/$/.exec(address);
  if (list !== null && init.method === "POST") {
    return groupCreated(list[1] ?? "", address, init, shop);
  }
  const one = /^\/api\/v1\/categories\/[^/]+\/groups\/([^/]+)\/$/.exec(address);
  return one === null ? null : groupChanged(one[1] ?? "", address, init, shop);
}

// The reads that answer from what a test gave, or from what the dashboard changed.
function managedRead(
  address: string,
  photos: Record<string, ProductPhoto[]>,
  groups: GroupRow[],
  orders: Map<string, Order>,
): Promise<Response> {
  return (
    photoListRead(address, photos) ??
    groupsAnswer(address, groups) ??
    orderAnswer(address, orders) ??
    reply({ detail: "Not found." }, 404)
  );
}

function seededOrders(answers: Answers): Map<string, Order> {
  const orders = new Map<string, Order>();
  if (answers.order !== undefined) orders.set(answers.order.id, answers.order);
  return orders;
}

export function openShop(at: string, answers: Answers = {}): Sent[] {
  const sent: Sent[] = [];
  const store = answers.store ?? STORE;
  const products = answers.products ?? [PUFFS];
  const categories = [...(answers.categories ?? [SNACKS])];

  const orders = seededOrders(answers);

  const banners = [...(answers.banners ?? [])];
  const groups = [...(answers.groups ?? [])];
  const photos: Record<string, ProductPhoto[]> = { ...(answers.extraPhotos ?? {}) };
  const photosOf = (product: Product): string[] =>
    answers.photos?.[product.id] ?? (product.photo === null ? [] : [product.photo]);
  const fixed = fixedAnswers(store, answers);
  fixed.set("/api/v1/banners/", banners);
  fixed.set("/api/v1/categories/", categories);

  const read = (address: string): Promise<Response> => {
    if (fixed.has(address)) return reply(fixed.get(address));
    // A product's own page answers from `products`, so a test that changes a product
    // (out of stock, say) sees that change there too, not only in a list.
    const detail = products.find((product) => address === `/api/v1/products/${product.id}/`);
    if (detail !== undefined) return reply({ ...detail, photos: photosOf(detail) });
    if (address === "/api/v1/products/" || address.startsWith("/api/v1/products/?")) {
      return list(address, products, photosOf);
    }
    return managedRead(address, photos, groups, orders);
  };

  const specialCases: ((address: string, init?: RequestInit) => Promise<Response> | null)[] = [
    // What a browser's fetch does when the connection is lost.
    (address) =>
      address === answers.unreachable ? Promise.reject(new TypeError("Failed to fetch")) : null,
    (address, init) => {
      if (!isBasketPost(address, init)) return null;
      const body = jsonBody(init);
      sent.push({ address, token: null, body });
      return basket(body, products);
    },
    (address, init) => authResponse(address, init, sent, answers.code ?? "123456"),
    (address, init) => {
      if (address !== "/api/v1/checkout/" || init?.method !== "POST") return null;
      const body = jsonBody(init);
      sent.push({ address, token: null, body });
      return checkoutResponse(body, products, answers, orders);
    },
    (address, init) =>
      init === undefined ? null : bannerResponse(address, init, { banners, sent, answers }),
    (address, init) => photoResponse(address, init, { photos, sent, answers }),
    (address, init) => categoryResponse(address, init, { categories, sent, answers }),
    (address, init) => groupResponse(address, init, { groups, sent, answers }),
  ];

  vi.stubGlobal("fetch", (address: string, init?: RequestInit) => {
    for (const specialCase of specialCases) {
      const answer = specialCase(address, init);
      if (answer !== null) return answer;
    }
    if (init?.method !== "PATCH") return read(address);
    return patchResponse(address, init, store, answers, sent);
  });
  vi.stubGlobal("scrollTo", () => undefined);
  window.history.replaceState(null, "", at);
  render(createElement(App));
  return sent;
}
