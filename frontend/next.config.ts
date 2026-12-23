import type { NextConfig } from "next";
const nextConfig: NextConfig = {
  skipTrailingSlashRedirect: true,
  experimental: { proxyClientMaxBodySize: "25mb", proxyTimeout: 180000 },
  async rewrites() {
    return [
      {
        source: "/api/reports/learning.csv",
        destination: `${process.env.BACKEND_URL || "http://127.0.0.1:8000"}/api/reports/learning.csv`,
      },
      {
        source: "/api/:path*",
        destination: `${process.env.BACKEND_URL || "http://127.0.0.1:8000"}/api/:path*/`,
      },
    ];
  },
  poweredByHeader: false,
};
export default nextConfig;
