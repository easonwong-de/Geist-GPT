import path from "node:path";
import type { NextConfig } from "next";

const config: NextConfig = {
  output: "export",
  turbopack: { root: path.resolve(__dirname, "..") },
  basePath: process.env.NODE_ENV === "production" ? "/geist-gpt" : "",
  devIndicators: false,
};

export default config;
