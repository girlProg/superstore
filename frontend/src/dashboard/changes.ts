import { patch, RequestFailed } from "../api/client";
import type { Day, HeaderColour, Store, Week } from "../api/types";
import { DAYS } from "../format";

export type Hours = Record<Day, { opens: string; closes: string }>;

export interface Draft {
  name: string;
  address: string;
  header: HeaderColour;
  hours: Hours;
  similarProducts: string;
  logoFile: File | null;
  removeLogo: boolean;
}

export function draftOf(store: Store): Draft {
  const empty = { opens: "", closes: "" };
  const week = store.opening_hours;
  const day = (name: Day) => (week === null ? empty : week[name]);
  return {
    name: store.name,
    address: store.address,
    header: store.look.header,
    hours: {
      monday: day("monday"),
      tuesday: day("tuesday"),
      wednesday: day("wednesday"),
      thursday: day("thursday"),
      friday: day("friday"),
      saturday: day("saturday"),
      sunday: day("sunday"),
    },
    similarProducts: String(store.similar_products),
    logoFile: null,
    removeLogo: false,
  };
}

// All empty clears the hours; anything in between is a week with gaps.
function weekOf(hours: Hours): Week | null {
  const times = DAYS.flatMap((day) => [hours[day].opens, hours[day].closes]);
  if (times.every((time) => time === "")) return null;
  if (times.includes("")) {
    throw new Error("Give an opening and a closing time for every day.");
  }
  return hours;
}

export const SIMILAR_PRODUCTS_MOST = 50;

function countOf(typed: string): number {
  const count = Number(typed);
  if (
    typed.trim() === "" ||
    !Number.isInteger(count) ||
    count < 1 ||
    count > SIMILAR_PRODUCTS_MOST
  ) {
    throw new Error(
      `Give how many similar products to show, from 1 to ${String(SIMILAR_PRODUCTS_MOST)}.`,
    );
  }
  return count;
}

export async function save(draft: Draft, token: string): Promise<Store> {
  const change = {
    name: draft.name,
    address: draft.address,
    look: { header: draft.header },
    opening_hours: weekOf(draft.hours),
    similar_products: countOf(draft.similarProducts),
    ...(draft.removeLogo && draft.logoFile === null ? { logo: null } : {}),
  };
  // The logo travels alone, as a file; it goes first so a refused picture saves nothing.
  if (draft.logoFile !== null) {
    const form = new FormData();
    form.append("logo", draft.logoFile);
    await patch<Store>("/api/v1/store/", token, form);
  }
  return patch<Store>("/api/v1/store/", token, change);
}

function sentences(body: unknown): string[] {
  if (typeof body === "string") return [body];
  if (typeof body !== "object" || body === null) return [];
  return Object.values(body).flatMap(sentences);
}

export function whyNotSaved(error: unknown): string {
  if (!(error instanceof RequestFailed)) {
    return error instanceof Error ? error.message : "The change was not saved.";
  }
  if (error.status === 401 || error.status === 403) {
    return "Your sign-in has ended. Reload this page to sign in again.";
  }
  const reasons = error.status === 400 ? sentences(error.body).join(" ") : "";
  return `The change was not saved. ${reasons}`.trim();
}
