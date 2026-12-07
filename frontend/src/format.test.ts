// FR-10: the home screen shows today's opening hours.
import { todaysHours } from "./format";
import { WEEK } from "./test-shop";

test("the hours are today's, with noon and midnight in their usual words", () => {
  const week = { ...WEEK, sunday: { opens: "12:00", closes: "00:30" } };
  // 6 Dec 2026 is a Sunday.
  const sunday = new Date(2026, 11, 6, 10, 0);

  expect(todaysHours(week, sunday)).toBe("Open today 12 pm to 12:30 am");
});
