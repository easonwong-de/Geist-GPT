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
