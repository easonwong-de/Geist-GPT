# Geist GPT

**Geist** **G**enerative **P**re-trained **T**ypeFace is a font that suggests what comes next as you type.

<img src=".github/hero.svg" width="100%" alt="The font suggests “you are absolutely right” after “you are a”.">

## Installation

Download the font from the [latest release](https://github.com/easonwong-de/Geist-GPT/releases/latest) or [build from source](CONTRIBUTING.md#build).

### Web

Copy `GeistGPT-Regular.ttf` next to your CSS.

```css
@font-face {
	font-family: "Geist GPT";
	src: url("./GeistGPT-Regular.ttf") format("truetype");
}

textarea,
[contenteditable="true"] {
	font-family: "Geist GPT", sans-serif;
	font-feature-settings: "calt" 1;
}
```

### Desktop

Install `GeistGPT-Regular.ttf` and select **Geist GPT** in your text editor.

> [!TIP]
> Use an editor that supports COLR v1 and enable contextual alternates (`calt`).

## How it works

OpenType substitution rules (GSUB) match what you type to a completion stored in the font. If several entries match, the most frequent one in the training data wins. COLR v1 draws the remaining text at half opacity. Only what you type becomes part of the document.

## Credits

Based on [Geist Regular](https://github.com/vercel/geist-font). Inspired by Shu Ding’s [Geist Mono Highlight](https://geist-mono-highlight.vercel.app/).

[Contributing](.github/CONTRIBUTING.md) · [Data credits](source/NOTICE.txt) · [SIL Open Font License 1.1](source/OFL.txt)
