import { defineConfig, devices } from "@playwright/test";

const baseURL = process.env.E2E_BASE_URL ?? "http://localhost:3000";

/**
 * Runs against an already running stack with a disposable database: see "End-to-end tests" in README.md.
 * One worker, because the specs share that database.
 */
export default defineConfig({
  testDir: "e2e",
  workers: 1,
  fullyParallel: false,
  retries: 0,
  reporter: "list",
  use: {
    baseURL,
    trace: "retain-on-failure",
    // The interface defaults to Russian; the specs read English labels.
    storageState: { cookies: [{ name: "NEXT_LOCALE", value: "en", domain: new URL(baseURL).hostname, path: "/", expires: -1, httpOnly: false, secure: false, sameSite: "Lax" }], origins: [] },
    ...devices["Desktop Chrome"],
  },
});
