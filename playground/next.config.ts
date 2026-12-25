import type { NextConfig } from "next";

const config: NextConfig = {
  output: "export",
  basePath: process.env.NODE_ENV === "production" ? "/geist-gpt" : "",
  devIndicators: false,
};

export default config;
