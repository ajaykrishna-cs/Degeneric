/**
 * jsdom environment that works with Bun.
 *
 * Bun ships an `undici` build without `interceptors.decompress`. jsdom 31
 * calls that function unconditionally when it creates its resource dispatcher,
 * so Vitest's built-in jsdom environment fails before a test runs. The tests do
 * not load subresources, so a pass-through interceptor is enough.
 */

import { createRequire } from "node:module";

import { builtinEnvironments, type Environment } from "vitest/environments";

const require = createRequire(import.meta.url);

const undici = require("undici") as {
  interceptors?: { decompress?: unknown };
};

if (
  undici.interceptors &&
  typeof undici.interceptors.decompress !== "function"
) {
  undici.interceptors.decompress = () => (dispatch: unknown) => dispatch;
}

const jsdom = builtinEnvironments.jsdom;

const environment: Environment = {
  name: "jsdom-bun",
  transformMode: jsdom.transformMode,
  setup: (global, options) => jsdom.setup(global, options),
};

export default environment;
