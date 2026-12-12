import type { NextConfig } from "next";

// The browser calls /api on this app; Next forwards it to the FastAPI service.
// This keeps the frontend same-origin, so no CORS or private-network prompt is
// needed. Set API_PROXY_TARGET to point at another API host.
const API_PROXY_TARGET = process.env.API_PROXY_TARGET ?? "http://127.0.0.1:8000";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  // Keep `next build` from replacing assets underneath a running dev server.
  // Development emits files such as `.next-dev/static/css/app/layout.css`;
  // production builds continue to use `.next`.
  distDir: process.env.NODE_ENV === "development" ? ".next-dev" : ".next",
  async rewrites() {
    return [
      {
        source: "/api/:path*",
        destination: `${API_PROXY_TARGET.replace(/\/+$/, "")}/api/:path*`,
      },
    ];
  },
};

export default nextConfig;
