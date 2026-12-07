import { useEffect, useState } from "react";

import { read, RequestFailed } from "./client";

export type Answer<T> =
  | { state: "loading" }
  | { state: "failed"; notFound: boolean }
  | { state: "ready"; data: T; replace: (data: T) => void };

type Held<T> = { address: string } & (
  { failed: true; notFound: boolean } | { failed: false; data: T }
);

export function useRead<T>(address: string): Answer<T> {
  const [held, setHeld] = useState<Held<T>>();

  useEffect(() => {
    let wanted = true;
    read<T>(address).then(
      (data) => {
        if (wanted) setHeld({ address, failed: false, data });
      },
      (error: unknown) => {
        const notFound = error instanceof RequestFailed && error.status === 404;
        if (wanted) setHeld({ address, failed: true, notFound });
      },
    );
    return () => {
      wanted = false;
    };
  }, [address]);

  // An answer held for another address must not show while this one loads.
  if (held?.address !== address) return { state: "loading" };
  if (held.failed) return { state: "failed", notFound: held.notFound };
  const replace = (data: T) => {
    setHeld({ address, failed: false, data });
  };
  return { state: "ready", data: held.data, replace };
}
