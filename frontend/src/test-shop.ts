// A stand-in for the backend, answering in the shapes its schema declares. All data is made up.
import { render } from "@testing-library/react";
import { createElement } from "react";

import type { Category, Product, Session, Store, Week } from "./api/types";
import { App } from "./App";

export const SNACKS: Category = { id: "0199b000-0000-7000-8000-000000000001", name: "Snacks" };

export const PUFFS: Product = {
  id: "0199b000-0000-7000-8000-000000000002",
  name: "Cheese puffs",
  size: "Big",
  price: "1700.50",
  photo: null,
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
  products?: Product[];
  // The code a customer is sent, checked by the sign-in screen's own mock.
  code?: string;
  similar?: Product[];
  session?: Session;
  refusal?: { status: number; body: unknown };
  unreachable?: string;
}

function reply(body: unknown, status = 200): Promise<Response> {
  return Promise.resolve(new Response(JSON.stringify(body), { status }));
}

function list(address: string, products: Product[]): Promise<Response> {
  const category = new URL(address, "http://localhost").searchParams.get("category");
  if (category !== null && !/^[0-9a-f-]{36}$/.test(category)) {
    return reply({ category: ["Must be a valid UUID."] }, 400);
  }
  return reply(products);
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

export function openShop(at: string, answers: Answers = {}): Sent[] {
  const sent: Sent[] = [];
  const store = answers.store ?? STORE;
  const products = answers.products ?? [PUFFS];

  const fixed = new Map<string, unknown>([
    ["/api/v1/store/", store],
    ["/api/v1/session/", answers.session ?? STAFF],
    ["/api/v1/categories/", [SNACKS]],
    [`/api/v1/products/${PUFFS.id}/similar/`, answers.similar ?? []],
  ]);

  const read = (address: string): Promise<Response> => {
    if (fixed.has(address)) return reply(fixed.get(address));
    // A product's own page answers from `products`, so a test that changes a product
    // (out of stock, say) sees that change there too, not only in a list.
    const detail = products.find((product) => address === `/api/v1/products/${product.id}/`);
    if (detail !== undefined) return reply(detail);
    if (address === "/api/v1/products/" || address.startsWith("/api/v1/products/?")) {
      return list(address, products);
    }
    return reply({ detail: "Not found." }, 404);
  };

  vi.stubGlobal("fetch", (address: string, init?: RequestInit) => {
    // What a browser's fetch does when the connection is lost.
    if (address === answers.unreachable) return Promise.reject(new TypeError("Failed to fetch"));
    if (isBasketPost(address, init)) {
      const body = jsonBody(init);
      sent.push({ address, token: null, body });
      return basket(body, products);
    }
    const authAnswer = authResponse(address, init, sent, answers.code ?? "123456");
    if (authAnswer !== null) return authAnswer;
    if (init?.method !== "PATCH") return read(address);
    const headers = new Headers(init.headers);
    sent.push({ address, token: headers.get("X-CSRFToken"), body: init.body });
    const { refusal } = answers;
    return refusal ? reply(refusal.body, refusal.status) : reply(store);
  });
  vi.stubGlobal("scrollTo", () => undefined);
  window.history.replaceState(null, "", at);
  render(createElement(App));
  return sent;
}
