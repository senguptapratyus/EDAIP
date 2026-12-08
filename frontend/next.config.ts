import type { NextConfig } from "next";

// Where the browser's /api/* calls are forwarded. Rewrites are fixed at build time, so the
// Docker image is built with BACKEND_INTERNAL_URL=http://backend:8000 (see the frontend Dockerfile).
const backend = process.env.BACKEND_INTERNAL_URL ?? "http://localhost:8000";

const nextConfig: NextConfig = {
  output: "standalone",
  cacheComponents: true,
  partialPrefetching: true,
  poweredByHeader: false,
  // Dev server only: on Windows we browse via 127.0.0.1 (localhost resolves to ::1 first), and
  // Next 16 blocks dev resources (HMR, chunks) for hosts not listed here.
  allowedDevOrigins: ["127.0.0.1"],
  // Old routes from before the sidebar was regrouped (docs/design/BRIEF.md §4).
  async redirects() {
    return [
      { source: "/admin", destination: "/settings", permanent: false },
      { source: "/dashboard", destination: "/reports", permanent: false },
      { source: "/conversion", destination: "/cleaning", permanent: false },
    ];
  },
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
