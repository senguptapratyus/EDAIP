import type { NextConfig } from "next";

// Where the browser's /api/* calls are forwarded. Rewrites are fixed at build time, so the
// Docker image is built with BACKEND_INTERNAL_URL=http://backend:8000 (see the frontend Dockerfile).
const backend = process.env.BACKEND_INTERNAL_URL ?? "http://localhost:8000";

const nextConfig: NextConfig = {
  output: "standalone",
  cacheComponents: true,
  partialPrefetching: true,
  poweredByHeader: false,
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${backend}/api/:path*` }];
  },
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
