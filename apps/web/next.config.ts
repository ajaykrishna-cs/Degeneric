import path from "node:path";
import type { NextConfig } from "next";

// Development and same-origin deployments can proxy /api on this app. A
// production build that calls the API directly must not bake a localhost
// target into its routes manifest. Set API_PROXY_TARGET to proxy to a remote
// API, or leave it unset when NEXT_PUBLIC_API_BASE_URL is set.
const DEV_API_PROXY_TARGET = "http://127.0.0.1:8000";
const API_PROXY_TARGET = (process.env.API_PROXY_TARGET ?? "").trim().replace(/\/+$/, "");
const PUBLIC_API_BASE_URL = (process.env.NEXT_PUBLIC_API_BASE_URL ?? "").trim();
const isDevelopment = process.env.NODE_ENV === "development";
const proxyTarget = API_PROXY_TARGET || (isDevelopment ? DEV_API_PROXY_TARGET : "");
const useApiProxy = Boolean(proxyTarget) && (isDevelopment || !PUBLIC_API_BASE_URL);

const nextConfig: NextConfig = {
  reactStrictMode: true,
  // Release builds set NEXT_STANDALONE=1. They use `output: "standalone"` so the
  // packaged app runs from `node server.js` without `node_modules`. Bun's store
  // makes symlinks that Windows may refuse, so the normal Bun build leaves this
  // off and keeps its usual output. Netlify does not set this variable.
  output: process.env.NEXT_STANDALONE === "1" ? "standalone" : undefined,
  // Release builds run from a copy outside the workspace. Pinning the trace root
  // to this app keeps the standalone output flat and stops Next from walking up
  // to the repository lockfiles.
  outputFileTracingRoot: path.join(__dirname),
  // Keep `next build` from replacing assets underneath a running dev server.
  // Development emits files such as `.next-dev/static/css/app/layout.css`;
  // production builds continue to use `.next`.
  distDir: process.env.NODE_ENV === "development" ? ".next-dev" : ".next",
  async rewrites() {
    if (!useApiProxy) return [];
    return [
      {
        source: "/api/:path*",
        destination: `${proxyTarget}/api/:path*`,
      },
    ];
  },
};

export default nextConfig;
