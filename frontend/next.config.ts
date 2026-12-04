import type { NextConfig } from "next";

const backend = (process.env.AERIS_API_ORIGIN || "http://localhost:8000")
  .replace(/\/+$/, "");

const nextConfig: NextConfig = {
  async rewrites() {
    return [
      {
        source: "/aeris-api/:path*",
        destination: `${backend}/api/:path*`,
      },
    ];
  },
};

export default nextConfig;