// FR-10: the home screen shows today's opening hours.
import { productCount, todaysHours } from "./format";
import { WEEK } from "./test-shop";

test("the hours are today's, with noon and midnight in their usual words", () => {
  const week = { ...WEEK, sunday: { opens: "12:00", closes: "00:30" } };
  // 6 Dec 2026 is a Sunday.
  const sunday = new Date(2026, 11, 6, 10, 0);

  expect(todaysHours(week, sunday)).toBe("Open today 12 pm to 12:30 am");
});

test("a single product is counted in the singular", () => {
  expect(productCount(1)).toBe("1 product");
});

test("any other count is counted in the plural", () => {
  expect(productCount(0)).toBe("0 products");
  expect(productCount(3)).toBe("3 products");
});
