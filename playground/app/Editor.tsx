"use client";

import { useRef, useState } from "react";
import styles from "./page.module.css";

const initialText = "you are a";

export default function Editor() {
  const [text, setText] = useState(initialText);
  const preview = useRef<HTMLDivElement>(null);

  return (
    <form id="playground" onReset={() => setText(initialText)}>
      <div aria-hidden="true" className={styles.preview} ref={preview}>
        {text.split(/[\n\u2028\u2029]/).map((line, index) => (
          <div key={index}>{line || <br />}</div>
        ))}
      </div>
      <textarea
        aria-label="Type to try Geist GPT"
        placeholder="Type here…"
        spellCheck={false}
        autoCorrect="off"
        autoCapitalize="off"
        autoComplete="off"
        defaultValue={initialText}
        onInput={(event) => setText(event.currentTarget.value)}
        onScroll={(event) => {
          if (preview.current) {
            preview.current.style.top = `-${event.currentTarget.scrollTop}px`;
          }
        }}
      />
    </form>
  );
}
