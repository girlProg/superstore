import type { OfferedSlot } from "../api/types";

function isoDate(moment: Date): string {
  const year = moment.getFullYear();
  const month = String(moment.getMonth() + 1).padStart(2, "0");
  const day = String(moment.getDate()).padStart(2, "0");
  return `${String(year)}-${month}-${day}`;
}

/** "Today" or "Tomorrow": the only two days delivery-slots ever offers. */
export function dayLabel(date: string, now: Date): string {
  if (date === isoDate(now)) return "Today";
  const tomorrow = new Date(now);
  tomorrow.setDate(tomorrow.getDate() + 1);
  if (date === isoDate(tomorrow)) return "Tomorrow";
  return date;
}

export interface SlotGroup {
  date: string;
  label: string;
  slots: OfferedSlot[];
}

/** Slots already come sorted by (date, start); this only groups what is already ordered. */
export function groupSlots(slots: OfferedSlot[], now: Date): SlotGroup[] {
  const groups: SlotGroup[] = [];
  for (const slot of slots) {
    const last = groups.at(-1);
    if (last?.date === slot.date) {
      last.slots.push(slot);
    } else {
      groups.push({ date: slot.date, label: dayLabel(slot.date, now), slots: [slot] });
    }
  }
  return groups;
}
