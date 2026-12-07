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

export const STAFF: Session = { is_staff: true, csrf_token: "generated-token" };

export interface Sent {
  address: string;
  token: string | null;
  body: unknown;
}

interface Answers {
  store?: Store;
  products?: Product[];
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

export function openShop(at: string, answers: Answers = {}): Sent[] {
  const sent: Sent[] = [];
  const store = answers.store ?? STORE;
  const products = answers.products ?? [PUFFS];

  const fixed = new Map<string, unknown>([
    ["/api/v1/store/", store],
    ["/api/v1/session/", answers.session ?? STAFF],
    ["/api/v1/categories/", [SNACKS]],
    [`/api/v1/products/${PUFFS.id}/`, PUFFS],
    [`/api/v1/products/${PUFFS.id}/similar/`, answers.similar ?? []],
  ]);

  const read = (address: string): Promise<Response> => {
    if (fixed.has(address)) return reply(fixed.get(address));
    if (address === "/api/v1/products/" || address.startsWith("/api/v1/products/?")) {
      return list(address, products);
    }
    return reply({ detail: "Not found." }, 404);
  };

  vi.stubGlobal("fetch", (address: string, init?: RequestInit) => {
    // What a browser's fetch does when the connection is lost.
    if (address === answers.unreachable) return Promise.reject(new TypeError("Failed to fetch"));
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
