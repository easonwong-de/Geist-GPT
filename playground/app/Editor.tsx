"use client";

import {
  defaultKeymap,
  deleteCharBackward,
  history,
  historyKeymap,
  insertNewline,
} from "@codemirror/commands";
import { EditorState } from "@codemirror/state";
import {
  drawSelection,
  EditorView,
  keymap,
  placeholder,
} from "@codemirror/view";
import { useEffect, useRef } from "react";
import styles from "./page.module.css";

const initialText = "You are a";
const stepMs = 80;

export default function Editor() {
  const formRef = useRef<HTMLFormElement>(null);
  const hostRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const form = formRef.current;
    const host = hostRef.current;
    if (!form || !host) return;

    let timer: number | null = null;
    let idleTimer: number | null = null;
    let animating = false;

    const markActive = () => {
      host.dataset.typing = "true";
      if (idleTimer !== null) {
        window.clearTimeout(idleTimer);
      }
      idleTimer = window.setTimeout(() => {
        delete host.dataset.typing;
        idleTimer = null;
      }, 700);
    };

    const stop = () => {
      animating = false;
      if (timer !== null) {
        window.clearTimeout(timer);
        timer = null;
      }
      if (idleTimer !== null) {
        window.clearTimeout(idleTimer);
        idleTimer = null;
      }
    };

    const view = new EditorView({
      parent: host,
      state: EditorState.create({
        doc: "",
        extensions: [
          EditorView.lineWrapping,
          drawSelection({ cursorBlinkRate: 1400, drawRangeCursor: false }),
          history(),
          keymap.of([...defaultKeymap, ...historyKeymap]),
          placeholder("Type here…"),
          EditorView.contentAttributes.of({
            "aria-label": "Type to try Geist GPT",
            spellcheck: "false",
            autocorrect: "off",
            autocapitalize: "off",
            autocomplete: "off",
          }),
          EditorView.updateListener.of((update) => {
            if (update.docChanged && !animating) {
              stop();
            }
            if (update.docChanged || update.selectionSet) {
              markActive();
            }
          }),
        ],
      }),
    });

    const replace = (value: string) => {
      view.dispatch({
        changes: { from: 0, to: view.state.doc.length, insert: value },
        selection: { anchor: value.length },
      });
    };

    const play = () => {
      stop();
      if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
        replace(initialText);
        return;
      }
      animating = true;
      let index = 0;
      replace("");
      const tick = () => {
        if (!animating) return;
        index += 1;
        replace(initialText.slice(0, index));
        if (index < initialText.length) {
          timer = window.setTimeout(tick, stepMs);
        } else {
          animating = false;
          timer = null;
        }
      };
      timer = window.setTimeout(tick, stepMs);
    };

    const onReset = (event: Event) => {
      event.preventDefault();
      play();
    };

    const onClear = () => {
      stop();
      replace("");
      view.focus();
    };

    const onKeyDown = (event: KeyboardEvent) => {
      if (view.hasFocus || event.metaKey || event.ctrlKey || event.altKey) {
        return;
      }
      const active = document.activeElement;
      if (active?.closest("a, button")) {
        return;
      }
      if (event.key.length === 1) {
        event.preventDefault();
        view.focus();
        view.dispatch(view.state.replaceSelection(event.key));
      } else if (event.key === "Backspace") {
        event.preventDefault();
        view.focus();
        deleteCharBackward(view);
      } else if (event.key === "Enter") {
        event.preventDefault();
        view.focus();
        insertNewline(view);
      }
    };

    form.addEventListener("reset", onReset);
    form.addEventListener("geist:clear", onClear);
    host.addEventListener("pointerdown", markActive);
    window.addEventListener("keydown", onKeyDown);
    view.focus();
    play();

    return () => {
      stop();
      form.removeEventListener("reset", onReset);
      form.removeEventListener("geist:clear", onClear);
      window.removeEventListener("keydown", onKeyDown);
      host.removeEventListener("pointerdown", markActive);
      view.destroy();
    };
  }, []);

  return (
    <form id="playground" ref={formRef}>
      <div ref={hostRef} className={styles.editor} />
    </form>
  );
}
