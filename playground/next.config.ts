import fs from "node:fs";
import os from "node:os";
import path from "node:path";

import type { NextConfig } from "next";

const localFont = path.resolve(
	__dirname,
	"../font/dist/GeistGPT-Regular.woff2",
);
const useLocalFont =
	process.env.NODE_ENV === "development" && fs.existsSync(localFont);
const npmFontVersion = JSON.parse(
	fs.readFileSync(
		path.resolve(__dirname, "node_modules/geist-gpt/package.json"),
		"utf8",
	),
).version;
const fontVersion = useLocalFont ? "local build" : `v${npmFontVersion}`;

const config: NextConfig = {
	output: "export",
	allowedDevOrigins: Object.values(os.networkInterfaces())
		.flatMap((entries) => entries ?? [])
		.filter((info) => info.family === "IPv4" && !info.internal)
		.map((info) => info.address),
	agentRules: false,
	experimental: { agentUpgrade: false },
	env: { NEXT_PUBLIC_FONT_VERSION: fontVersion },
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
