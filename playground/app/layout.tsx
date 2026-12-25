import type { Metadata } from "next";
import type { ReactNode } from "react";
import styles from "./page.module.css";

const url = "https://easonwong.de/geist-gpt";

export const metadata: Metadata = {
  metadataBase: new URL("/", url),
  alternates: { canonical: url },
  openGraph: { url },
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
