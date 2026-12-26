import type { Metadata } from "next";
import type { ReactNode } from "react";
import "geist-gpt/index.css";
import favicon from "./icons/favicon.svg";
import opengraphImage from "./images/opengraph-image.png";
import styles from "./page.module.css";

const url = "https://easonwong.de/geist-gpt";

export const metadata: Metadata = {
  metadataBase: new URL("/", url),
  alternates: { canonical: url },
  icons: { icon: favicon.src },
  openGraph: {
    url,
    images: [
      {
        url: opengraphImage.src,
        width: opengraphImage.width,
        height: opengraphImage.height,
        alt: "Geist GPT suggests “you are absolutely right” after “you are a” in a text editor.",
      },
    ],
  },
  title: "Geist GPT",
  description:
    "Try Geist GPT, a font that suggests what comes next as you type.",
};

export default function Layout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body className={styles.page}>{children}</body>
    </html>
  );
}
