const backend = process.env.RELAY_API_URL || "http://127.0.0.1:8010";
export default {
  devIndicators: false,
  agentRules: false,
  async redirects() {
    return [{ source: "/devices", destination: "/#devices", permanent: false }];
  },
  // A chat answer waits for the model to finish its checks. The default cuts it at 30 seconds.
  experimental: { agentUpgrade: false, proxyTimeout: 300_000 },
  async rewrites() {
    return [{ source: "/api/:path*", destination: backend + "/api/:path*" }];
  },
};
