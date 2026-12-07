import type { components } from "./schema";

// The generator marks a field optional when a request may leave it out; every
// answer carries all of them.
export type Category = components["schemas"]["Category"];
export type Product = Required<components["schemas"]["Product"]>;
export type Store = Required<components["schemas"]["Store"]>;
export type Session = components["schemas"]["Session"];
export type Week = components["schemas"]["Week"];
export type Day = keyof Week;
export type HeaderColour = components["schemas"]["HeaderEnum"];
