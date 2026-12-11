import type { NextConfig } from "next";

const apiOrigin = process.env.AUTOPSY_API_URL ?? "http://127.0.0.1:3001";

const nextConfig: NextConfig = {
  agentRules: false,
  experimental: { agentUpgrade: false },
  webpack(config, { dev }) {
    if (dev) {
      config.watchOptions = {
        ...config.watchOptions,
        poll: 1000,
        aggregateTimeout: 300,
        ignored: [
          "**/.git/**",
          "**/.venv/**",
          "**/.pnpm-store/**",
          "**/node_modules/**",
          "**/.next/**",
          "**/artifacts/**",
          "**/dist/**",
          "**/build/**",
        ],
      };
    }
    return config;
  },
  async rewrites() {
    return [
      { source: "/api/:path*", destination: `${apiOrigin}/api/:path*` },
      { source: "/reports/:path*", destination: `${apiOrigin}/reports/:path*` },
    ];
  },
};

export default nextConfig;
