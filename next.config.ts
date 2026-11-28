import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // standalone for the VPS/docker primary; export for the GitHub Pages fallback
  output: process.env.NEXT_OUTPUT === "export" ? "export" : "standalone",
  images: process.env.NEXT_OUTPUT === "export" ? { unoptimized: true } : undefined,
  /* config options here */
  typescript: {
    ignoreBuildErrors: true,
  },
  reactStrictMode: false,
};

export default nextConfig;
