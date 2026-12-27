"use client";

import {
	defaultKeymap,
	history,
	historyKeymap,
	isolateHistory,
} from "@codemirror/commands";
import { Compartment, EditorState } from "@codemirror/state";
import {
	Decoration,
	drawSelection,
	EditorView,
	keymap,
	placeholder,
} from "@codemirror/view";
import { useEffect, useRef } from "react";

import styles from "./page.module.css";

const initialText = "You are a";
const stepMs = 100;
const blinkDelayMs = 700;
const demoEvent = "input.type.demo";

const suppressPreview = Decoration.mark({
	attributes: { style: 'font-feature-settings: "calt" 0' },
});

const editorExtensions = [
	EditorView.decorations.compute(["doc"], ({ doc }) => {
		const ranges = [];
		let from = 0;
		for (const line of doc.iterLines()) {
			const prefix = line.match(/^.*[^\x20-\x7e\u00a0‘’“”–—…]/u)?.[0];
			if (prefix) {
				let end = prefix.length;
				if (/[\p{L}\p{M}\p{N}]$/u.test(prefix)) {
					const rest = line.slice(end).match(/^[a-z0-9'’_]+/i);
					end += rest?.[0].length ?? 0;
				}
				ranges.push(suppressPreview.range(from, from + end));
			}
			from += line.length + 1;
		}
		return Decoration.set(ranges);
	}),
	EditorView.lineWrapping,
	EditorView.scrollMargins.of(() => ({ top: 6, bottom: 6 })),
	drawSelection({
		cursorBlinkRate: 0,
		drawRangeCursor: false,
		iosSelectionHandles: false,
	}),
	history(),
	keymap.of([...defaultKeymap, ...historyKeymap]),
	placeholder("Type here…"),
	EditorView.contentAttributes.compute(["selection"], (state) => ({
		"aria-label": "Type to try Geist GPT",
		class: state.selection.main.empty ? "" : styles.selected,
		spellcheck: "false",
		autocorrect: "off",
		autocapitalize: "off",
		autocomplete: "off",
	})),
];

export default function Editor() {
	const formRef = useRef<HTMLFormElement>(null);

	useEffect(() => {
		const form = formRef.current;
		if (!form) return;

		const listeners = new AbortController();
		const { signal } = listeners;
		const input = new Compartment();
		const coarsePointer = window.matchMedia("(pointer: coarse)");
		let initialDemoPending = true;
		let demoTimer: number | undefined;
		let blinkTimer: number | undefined;

		const resumeBlink = () => {
			window.clearTimeout(blinkTimer);
			delete form.dataset.steady;
		};

		const stopDemo = () => {
			initialDemoPending = false;
			window.clearInterval(demoTimer);
			demoTimer = undefined;
			resumeBlink();
		};

		const view = new EditorView({
			parent: form,
			extensions: [
				editorExtensions,
				input.of(EditorState.readOnly.of(false)),
				EditorView.domEventObservers({
					blur(event, view) {
						if (!coarsePointer.matches && !event.relatedTarget)
							return;
						const { main } = view.state.selection;
						if (coarsePointer.matches && !main.empty) {
							view.dispatch({ selection: { anchor: main.head } });
						}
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
					if (!update.docChanged && !update.selectionSet) return;
					const { state, transactions } = update;
					if (state.readOnly) return;
					if (transactions.some((tr) => tr.isUserEvent(demoEvent)))
						return;

					initialDemoPending = false;
					resumeBlink();
					if (state.selection.main.empty) {
						form.dataset.steady = "true";
						blinkTimer = window.setTimeout(
							resumeBlink,
							blinkDelayMs,
						);
					}
				}),
			],
		});

		const blockDemoKeys = (event: KeyboardEvent) => {
			if (!view.state.readOnly || event.metaKey || event.ctrlKey) return;
			if (event.key === "Tab") return;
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
			stopDemo();
			if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
				replace(initialText, "full");
				return;
			}

			let index = 0;
			form.dataset.steady = "true";
			demoTimer = window.setInterval(() => {
				index += 1;
				const done = index === initialText.length;
				if (done) stopDemo();
				replace(
					initialText.slice(0, index),
					done ? "after" : undefined,
				);
			}, stepMs);
			replace("", "before");
		};

		const onAction = (event: Event) => {
			event.preventDefault();
			if (coarsePointer.matches) view.contentDOM.blur();
			if (event.type === "reset") {
				play();
			} else {
				stopDemo();
				replace("", "full");
			}
			if (!coarsePointer.matches) view.focus();
		};

		const focusIfIdle = () => {
			if (
				!coarsePointer.matches &&
				document.hasFocus() &&
				document.activeElement === document.body
			) {
				view.focus();
			}
		};

		const syncWindowFocus = () => {
			form.toggleAttribute("data-inactive", !document.hasFocus());
			focusIfIdle();
		};

		const playWhenReady = async () => {
			await document.fonts.ready;
			if (!initialDemoPending) return;
			focusIfIdle();
			play();
		};

		form.addEventListener("keydown", blockDemoKeys, {
			capture: true,
			signal,
		});
		form.addEventListener("reset", onAction, { signal });
		form.addEventListener("submit", onAction, { signal });
		document.addEventListener("click", focusIfIdle, { signal });
		window.addEventListener("blur", syncWindowFocus, { signal });
		window.addEventListener("focus", syncWindowFocus, { signal });
		window.addEventListener("pageshow", syncWindowFocus, { signal });

		syncWindowFocus();
		if (document.readyState === "complete") {
			void playWhenReady();
		} else {
			window.addEventListener("load", playWhenReady, {
				once: true,
				signal,
			});
		}

		return () => {
			stopDemo();
			listeners.abort();
			view.destroy();
		};
	}, []);

	return <form id="playground" ref={formRef} className={styles.editor} />;
}
