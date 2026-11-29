import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  experimental: {
    // The order API allows 200 MiB of files, plus the order part and multipart headers.
    proxyClientMaxBodySize: "202mb",
  },
  async rewrites() {
    return [
      {
        source: "/api/:path*",
        destination: "http://localhost:8000/api/:path*",
      },
      {
        source: "/uploads/:path*",
        destination: "http://localhost:8000/uploads/:path*",
      },
    ];
  },
};

export default nextConfig;
