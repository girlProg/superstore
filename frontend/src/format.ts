import type { Day, Week } from "./api/types";

export const DAYS: readonly Day[] = [
  "monday",
  "tuesday",
  "wednesday",
  "thursday",
  "friday",
  "saturday",
  "sunday",
];

// Works on the text the backend sends, so no price passes through a binary fraction.
export function priceParts(price: string): { naira: string; kobo: string | null } {
  const [whole = "0", fraction = "00"] = price.split(".");
  const naira = whole.replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  const kobo = fraction.padEnd(2, "0");
  return { naira, kobo: kobo === "00" ? null : kobo };
}

export function clock(time: string): string {
  const [hours = "0", minutes = "00"] = time.split(":");
  const hour = Number(hours);
  const shown = String(hour % 12 || 12) + (minutes === "00" ? "" : `:${minutes}`);
  return `${shown} ${hour < 12 ? "am" : "pm"}`;
}

export function todaysHours(week: Week, now: Date): string {
  const today = new Intl.DateTimeFormat("en-US", { weekday: "long" }).format(now).toLowerCase();
  const day = DAYS.find((name) => name === today) ?? "monday";
  return `Open today ${clock(week[day].opens)} to ${clock(week[day].closes)}`;
}

export function productCount(number: number): string {
  return number === 1 ? "1 product" : `${String(number)} products`;
}

// A date already in the shop's own timezone: reading it back as a Date and letting
// the browser re-resolve the zone could land on the day before or after.
export function niceDate(date: string): string {
  const [year = "1970", month = "1", day = "1"] = date.split("-");
  const asDate = new Date(Number(year), Number(month) - 1, Number(day));
  return new Intl.DateTimeFormat("en-GB", {
    weekday: "short",
    day: "numeric",
    month: "short",
  }).format(asDate);
}
