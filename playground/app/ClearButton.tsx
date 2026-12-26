"use client";

import styles from "./page.module.css";

export default function ClearButton() {
  return (
    <button
      form="playground"
      type="button"
      onClick={(event) => {
        event.currentTarget.form?.dispatchEvent(new Event("geist:clear"));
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
