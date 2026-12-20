import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  distDir: process.env.FARMCHAIN_DIST_DIR || ".next",
  reactStrictMode: true,
  devIndicators: false,
  transpilePackages: ["three"],
  async rewrites() {
    // Hosted deployments use the authenticated server gateway below.
    if (process.env.FARMCHAIN_PROXY_SECRET) return [];
    const backend = (process.env.FARMCHAIN_BACKEND_URL || process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000").replace(/\/$/, "");
    return [{ source: "/backend/:path*", destination: `${backend}/:path*` }];
  },
  async headers(){return [{source:"/consumer-sw.js",headers:[{key:"Cache-Control",value:"no-cache, no-store, must-revalidate"},{key:"Service-Worker-Allowed",value:"/trace"}]}];},
};

export default nextConfig;
