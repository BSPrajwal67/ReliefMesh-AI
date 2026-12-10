import type { NextConfig } from "next";

const isProd = process.env.VERCEL === "1" || process.env.NODE_ENV === "production";
const rawBase = process.env.NEXT_PUBLIC_API_BASE_URL?.trim();

if (isProd && (!rawBase || rawBase.includes("127.0.0.1") || rawBase.includes("localhost"))) {
  throw new Error(
    "NEXT_PUBLIC_API_BASE_URL must be set to your deployed backend URL (e.g. https://reliefmesh-api.vercel.app) in production."
  );
}

const apiBase = (rawBase || "http://127.0.0.1:8000").replace(/\/$/, "");

const nextConfig: NextConfig = {
  async rewrites() {
    return [
      {
        source: "/api/:path*",
        destination: `${apiBase}/api/:path*`,
      },
    ];
  },
};

export default nextConfig;
