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
        <path d="M6 6l12 12M18 6 6 18" />
      </svg>
      Clear
    </button>
  );
}
