import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  output: 'standalone',
  async redirects() {
    return [
      {
        source: '/',
        has: [{ type: 'cookie', key: 'token' }],
        destination: '/t/new',
        permanent: false,
      },
    ];
  },
};

export default nextConfig;
