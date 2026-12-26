import fs from "node:fs";
import path from "node:path";
import type { NextConfig } from "next";

const localFont = path.resolve(
  __dirname,
  "../font/dist/GeistGPT-Regular.woff2",
);
const useLocalFont =
  process.env.NODE_ENV === "development" && fs.existsSync(localFont);

const config: NextConfig = {
  output: "export",
  agentRules: false,
  experimental: { agentUpgrade: false },
  turbopack: {
    root: path.resolve(__dirname, ".."),
    resolveAlias: useLocalFont
      ? { "geist-gpt/index.css": "./local-font.css" }
      : {},
  },
  basePath: process.env.NODE_ENV === "production" ? "/geist-gpt" : "",
  devIndicators: false,
};

export default config;
