"use client";

import {
	defaultKeymap,
	history,
	historyKeymap,
	isolateHistory,
} from "@codemirror/commands";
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
const demoEvent = "input.type.demo";

export default function Editor() {
	const formRef = useRef<HTMLFormElement>(null);

	useEffect(() => {
		const form = formRef.current;
		if (!form) return;

		let demoTimer: number | undefined;
		let blinkTimer: number | undefined;

		const stop = () => {
			window.clearInterval(demoTimer);
			window.clearTimeout(blinkTimer);
			delete form.dataset.steady;
		};

		const view = new EditorView({
			parent: form,
			extensions: [
				EditorView.lineWrapping,
				drawSelection({ cursorBlinkRate: 0, drawRangeCursor: false }),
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
				EditorView.domEventObservers({
					blur(event, view) {
						if (!event.relatedTarget) return;
						const selection = window.getSelection();
						if (
							selection &&
							view.contentDOM.contains(selection.anchorNode)
						) {
							selection.removeAllRanges();
						}
					},
				}),
				EditorView.updateListener.of((update) => {
					const { docChanged, selectionSet, transactions, state } =
						update;
					if (!docChanged && !selectionSet) return;
					const demo = transactions.some((tr) =>
						tr.isUserEvent(demoEvent),
					);
					if (demo) return;

					stop();
					if (!docChanged && state.selection.main.empty) {
						form.dataset.steady = "true";
						blinkTimer = window.setTimeout(stop, 700);
					}
				}),
			],
		});

		const replace = (
			value: string,
			boundary?: "before" | "after" | "full",
		) => {
			view.dispatch({
				changes: { from: 0, to: view.state.doc.length, insert: value },
				selection: { anchor: value.length },
				userEvent: demoEvent,
				annotations: boundary && isolateHistory.of(boundary),
			});
		};

		const play = () => {
			stop();
			if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
				replace(initialText, "full");
				return;
			}

			let index = 0;
			replace("", "before");
			form.dataset.steady = "true";
			demoTimer = window.setInterval(() => {
				index += 1;
				const done = index === initialText.length;
				replace(
					initialText.slice(0, index),
					done ? "after" : undefined,
				);
				if (done) stop();
			}, stepMs);
		};

		const onReset = (event: Event) => {
			event.preventDefault();
			view.focus();
			play();
		};

		const onClear = (event: Event) => {
			event.preventDefault();
			stop();
			replace("", "full");
			view.focus();
		};

		const focusIfIdle = () => {
			if (document.activeElement !== document.body) return;
			if (document.hasFocus()) view.focus();
		};

		let focusFrame: number;
		const scheduleFocus = () => {
			cancelAnimationFrame(focusFrame);
			focusFrame = requestAnimationFrame(focusIfIdle);
		};

		form.addEventListener("reset", onReset);
		form.addEventListener("submit", onClear);
		document.addEventListener("focusout", scheduleFocus);
		window.addEventListener("focus", scheduleFocus);
		focusIfIdle();
		play();

		return () => {
			stop();
			cancelAnimationFrame(focusFrame);
			form.removeEventListener("reset", onReset);
			form.removeEventListener("submit", onClear);
			document.removeEventListener("focusout", scheduleFocus);
			window.removeEventListener("focus", scheduleFocus);
			view.destroy();
		};
	}, []);

	return <form id="playground" ref={formRef} className={styles.editor} />;
}
