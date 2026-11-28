import { render } from "@testing-library/react";

import { App } from "./App";

test("the app renders no screen yet", () => {
  const { container } = render(<App />);
  expect(container).toBeEmptyDOMElement();
});
