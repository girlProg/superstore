import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// `make web` serves the shop and passes the backend's addresses on to `make run`, so
// both answer on one address and the admin's sign-in works. The Host header is kept,
// because Django refuses a save whose page and host differ.
const backend = { target: "http://localhost:8050" };
const adminPath = `/${process.env["DJANGO_ADMIN_PATH"] ?? "control-room/"}`;

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: { "/api": backend, "/media": backend, "/static": backend, [adminPath]: backend },
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./src/test-setup.ts"],
    coverage: {
      provider: "v8",
      include: ["src/**/*.{ts,tsx}"],
      exclude: ["src/main.tsx", "src/test-setup.ts", "src/**/*.test.{ts,tsx}"],
      thresholds: { lines: 90, functions: 90, branches: 90, statements: 90 },
    },
  },
});
