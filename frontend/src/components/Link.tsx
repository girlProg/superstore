import type { AnchorHTMLAttributes, MouseEvent } from "react";

import { navigate } from "../router";

type Props = AnchorHTMLAttributes<HTMLAnchorElement> & { to: string };

export function Link({ to, children, ...rest }: Props) {
  const follow = (event: MouseEvent) => {
    // A modified click asks the browser for a new tab or window.
    if (event.metaKey || event.ctrlKey || event.shiftKey) return;
    event.preventDefault();
    navigate(to);
  };
  return (
    <a {...rest} href={to} onClick={follow}>
      {children}
    </a>
  );
}
