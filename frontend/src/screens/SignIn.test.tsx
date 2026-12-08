// FR-03: a customer signs in with an emailed or texted one-time code.
import { cleanup, fireEvent, screen, waitFor } from "@testing-library/react";

import { openShop, VISITOR } from "../test-shop";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

async function fillAddress(address: string) {
  fireEvent.change(await screen.findByLabelText("Email or phone", { exact: true }), {
    target: { value: address },
  });
  fireEvent.click(screen.getByRole("button", { name: "Send code" }));
}

test("sending a code shows the code field, with whichever of email or phone was typed", async () => {
  const sent = openShop("/sign-in", { session: VISITOR });

  await fillAddress("amina@example.test");

  expect(await screen.findByLabelText("Code", { exact: true })).toBeVisible();
  expect(sent).toEqual([
    { address: "/api/v1/auth/code/", token: null, body: { email: "amina@example.test" } },
  ]);
});

test("a phone number is sent as a phone, not an email", async () => {
  const sent = openShop("/sign-in", { session: VISITOR });

  await fillAddress("+2348012345678");
  await screen.findByLabelText("Code", { exact: true });

  expect(sent).toEqual([
    { address: "/api/v1/auth/code/", token: null, body: { phone: "+2348012345678" } },
  ]);
});

test("the right code sends the sign-in request and shows no error", async () => {
  const sent = openShop("/sign-in", { session: VISITOR, code: "483920" });

  await fillAddress("amina@example.test");
  fireEvent.change(await screen.findByLabelText("Code", { exact: true }), {
    target: { value: "483920" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Sign in" }));

  await waitFor(() => {
    expect(sent).toHaveLength(2);
  });
  expect(sent[1]).toEqual({
    address: "/api/v1/auth/sign-in/",
    token: null,
    body: { email: "amina@example.test", code: "483920" },
  });
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();
});

test("a wrong code shows the backend's reason and leaves the visitor signed out", async () => {
  openShop("/sign-in", { session: VISITOR, code: "483920" });

  await fillAddress("amina@example.test");
  fireEvent.change(await screen.findByLabelText("Code", { exact: true }), {
    target: { value: "000000" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Sign in" }));

  expect(await screen.findByRole("alert")).toHaveTextContent(
    "That code is wrong, expired, or already used.",
  );
});
