"use client";

import {
	defaultKeymap,
	history,
	historyKeymap,
	isolateHistory,
} from "@codemirror/commands";
import { Compartment, EditorState } from "@codemirror/state";
import {
	drawSelection,
	EditorView,
	keymap,
	placeholder,
} from "@codemirror/view";
import { useEffect, useRef } from "react";

import styles from "./page.module.css";

const initialText = "You are a";
const stepMs = 100;
const demoEvent = "input.type.demo";

export default function Editor() {
	const formRef = useRef<HTMLFormElement>(null);

	useEffect(() => {
		const form = formRef.current;
		if (!form) return;

		const listeners = new AbortController();
		const { signal } = listeners;
		const input = new Compartment();
		let initialDemoPending = true;
		let demoTimer: number | undefined;
		let blinkTimer: number | undefined;

		const stop = () => {
			initialDemoPending = false;
			window.clearInterval(demoTimer);
			demoTimer = undefined;
			window.clearTimeout(blinkTimer);
			delete form.dataset.steady;
		};

		const view = new EditorView({
			parent: form,
			extensions: [
				EditorView.lineWrapping,
				EditorView.scrollMargins.of(() => ({ top: 6, bottom: 6 })),
				drawSelection({ cursorBlinkRate: 0, drawRangeCursor: false }),
				history(),
				keymap.of([...defaultKeymap, ...historyKeymap]),
				placeholder("Type here…"),
				input.of(EditorState.readOnly.of(false)),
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
					if (demo || state.readOnly) return;

					stop();
					if (state.selection.main.empty) {
						form.dataset.steady = "true";
						blinkTimer = window.setTimeout(stop, 700);
					}
				}),
			],
		});

		const blockInput = (event: KeyboardEvent | InputEvent) => {
			if (!view.state.readOnly) return;
			if (
				event instanceof KeyboardEvent &&
				(event.metaKey || event.ctrlKey || event.key === "Tab")
			) return;
			event.preventDefault();
			event.stopPropagation();
		};

		const replace = (
			value: string,
			boundary?: "before" | "after" | "full",
		) => {
			const playing = demoTimer !== undefined;
			view.dispatch({
				changes: { from: 0, to: view.state.doc.length, insert: value },
				selection: { anchor: value.length },
				userEvent: demoEvent,
				annotations: boundary && isolateHistory.of(boundary),
				effects:
					playing !== view.state.readOnly
						? input.reconfigure(EditorState.readOnly.of(playing))
						: undefined,
			});
		};

		const play = () => {
			stop();
			if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
				replace(initialText, "full");
				return;
			}

			let index = 0;
			form.dataset.steady = "true";
			demoTimer = window.setInterval(() => {
				index += 1;
				const done = index === initialText.length;
				if (done) stop();
				replace(
					initialText.slice(0, index),
					done ? "after" : undefined,
				);
			}, stepMs);
			replace("", "before");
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

		const playWhenReady = async () => {
			await document.fonts.ready;
			if (!initialDemoPending) return;
			focusIfIdle();
			play();
		};

		const capture = { signal, capture: true };
		form.addEventListener("keydown", blockInput, capture);
		form.addEventListener("beforeinput", blockInput, capture);
		form.addEventListener("reset", onReset, { signal });
		form.addEventListener("submit", onClear, { signal });
		document.addEventListener("focusout", scheduleFocus, { signal });
		window.addEventListener("focus", scheduleFocus, { signal });
		window.addEventListener("pageshow", scheduleFocus, { signal });

		focusIfIdle();
		if (document.readyState === "complete") {
			void playWhenReady();
		} else {
			window.addEventListener("load", playWhenReady, {
				once: true,
				signal,
			});
		}

		return () => {
			stop();
			listeners.abort();
			cancelAnimationFrame(focusFrame);
			view.destroy();
		};
	}, []);

	return <form id="playground" ref={formRef} className={styles.editor} />;
}
