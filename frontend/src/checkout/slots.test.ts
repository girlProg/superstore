import { dayLabel, groupSlots } from "./slots";

const NOW = new Date(2026, 11, 8, 10, 0, 0);

test("dayLabel names today and tomorrow, and shows any other date as itself", () => {
  expect(dayLabel("2026-12-08", NOW)).toBe("Today");
  expect(dayLabel("2026-12-09", NOW)).toBe("Tomorrow");
  expect(dayLabel("2026-12-25", NOW)).toBe("2026-12-25");
});

test("groupSlots keeps already-sorted slots together by date, in order", () => {
  const slots = [
    { date: "2026-12-08", start: "14:00", end: "15:00" },
    { date: "2026-12-08", start: "15:00", end: "16:00" },
    { date: "2026-12-09", start: "10:00", end: "11:00" },
  ];
  expect(groupSlots(slots, NOW)).toEqual([
    { date: "2026-12-08", label: "Today", slots: slots.slice(0, 2) },
    { date: "2026-12-09", label: "Tomorrow", slots: [slots[2]] },
  ]);
});

test("groupSlots of nothing offered is an empty list", () => {
  expect(groupSlots([], NOW)).toEqual([]);
});
