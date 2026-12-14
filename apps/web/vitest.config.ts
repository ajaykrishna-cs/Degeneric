import { defineConfig } from "vitest/config";
import { fileURLToPath } from "node:url";

export default defineConfig({
  test: {
    environment: "node",
    environmentMatchGlobs: [
      ["lib/analysis-form.integration.test.tsx", "./lib/vitest-environment-jsdom.ts"],
      ["lib/improvement-prompt.test.tsx", "./lib/vitest-environment-jsdom.ts"],
      ["lib/improvement-selection.test.tsx", "./lib/vitest-environment-jsdom.ts"],
      ["lib/report-shell.test.tsx", "./lib/vitest-environment-jsdom.ts"],
    ],
    include: ["lib/**/*.test.ts", "lib/**/*.test.tsx"],
    exclude: ["node_modules/**", ".next/**", "../../.venv/**"],
  },
  resolve: {
    alias: {
      "@": fileURLToPath(new URL(".", import.meta.url)),
    },
  },
  esbuild: { jsx: "automatic" },
});
