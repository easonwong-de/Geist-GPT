"use client";

import styles from "./page.module.css";

export default function ClearButton() {
  return (
    <button
      form="playground"
      type="button"
      onClick={(event) => {
        const textarea = event.currentTarget.form?.querySelector("textarea");
        if (!textarea) return;
        textarea.value = "";
        textarea.dispatchEvent(new Event("input", { bubbles: true }));
        textarea.focus();
      }}
    >
      <span
        className={`${styles.icon} ${styles.clearIcon}`}
        aria-hidden="true"
      />
      Clear
    </button>
  );
}
