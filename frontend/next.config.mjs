const backend = process.env.RELAY_API_URL || "http://127.0.0.1:8000";
export default {
  devIndicators: false,
  agentRules: false,
  experimental: { agentUpgrade: false },
  async rewrites() {
    return [{ source: "/api/:path*", destination: backend + "/api/:path*" }];
  },
};
