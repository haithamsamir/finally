import type { NextConfig } from "next";

const isDev = process.env.NODE_ENV === "development";

const tailwind: NextConfig = {
  turbopack: { rules: { "*.css": { loaders: ["@tailwindcss/turbopack"], as: "*.css" } } },
};

/** Static export for production; in dev, proxy /api to the FastAPI backend. */
const nextConfig: NextConfig = isDev
  ? {
      ...tailwind,
      async rewrites() {
        return [{ source: "/api/:path*", destination: "http://localhost:8000/api/:path*" }];
      },
    }
  : { ...tailwind, output: "export" };

export default nextConfig;
