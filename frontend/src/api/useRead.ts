import { useEffect, useState } from "react";

import { read } from "./client";

export type Answer<T> =
  | { state: "loading" }
  | { state: "failed" }
  | { state: "ready"; data: T; replace: (data: T) => void };

type Held<T> = { address: string } & ({ failed: true } | { failed: false; data: T });

export function useRead<T>(address: string): Answer<T> {
  const [held, setHeld] = useState<Held<T>>();

  useEffect(() => {
    let wanted = true;
    read<T>(address).then(
      (data) => {
        if (wanted) setHeld({ address, failed: false, data });
      },
      () => {
        if (wanted) setHeld({ address, failed: true });
      },
    );
    return () => {
      wanted = false;
    };
  }, [address]);

  // An answer held for another address must not show while this one loads.
  if (held?.address !== address) return { state: "loading" };
  if (held.failed) return { state: "failed" };
  const replace = (data: T) => {
    setHeld({ address, failed: false, data });
  };
  return { state: "ready", data: held.data, replace };
}
