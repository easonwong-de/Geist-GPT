"use client";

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
      <svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true">
        <path d="M3 3l18 18M21 3 3 21" />
      </svg>
      Clear
    </button>
  );
}
