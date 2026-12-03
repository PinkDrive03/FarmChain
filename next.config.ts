import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  distDir: process.env.FARMCHAIN_DIST_DIR || ".next",
  reactStrictMode: true,
  devIndicators: false,
  transpilePackages: ["three"],
  async headers(){return [{source:"/consumer-sw.js",headers:[{key:"Cache-Control",value:"no-cache, no-store, must-revalidate"},{key:"Service-Worker-Allowed",value:"/trace"}]}];},
};

export default nextConfig;
