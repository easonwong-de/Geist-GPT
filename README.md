<h1 align="center">Geist GPT</h1>

<p align="center">
  <strong>Geist</strong> <strong>G</strong>enerative <strong>P</strong>re-trained <strong>T</strong>ypeFace is a font that suggests what comes next as you type.
</p>

<p align="center">
  <a href="https://easonwong.de/geist-gpt">Try it</a> ·
  <a href="https://github.com/easonwong-de/Geist-GPT/releases/latest/download/GeistGPT-Regular.ttf">Download TTF</a> ·
  <a href="https://github.com/easonwong-de/Geist-GPT/releases/latest/download/GeistGPT-Regular.woff2">Download WOFF2</a>
</p>

<img src=".github/hero.svg" width="100%" alt="The font suggests “you are absolutely right” after “you are a”.">

## Installation

### Desktop

Install via Homebrew on macOS:

```sh
brew install --cask easonwong-de/tap/font-geist-gpt
```

Or install `GeistGPT-Regular.ttf` manually, then select **Geist GPT** in your text editor.

### Web

Install via npm:

```sh
npm install geist-gpt
```

```js
import "geist-gpt/index.css";
```

Or place `GeistGPT-Regular.woff2` next to your CSS:

```css
@font-face {
	font-family: "Geist GPT";
	src: url("./GeistGPT-Regular.woff2") format("woff2");
}
```

Then enable contextual alternates (`calt`):

```css
textarea,
[contenteditable="true"] {
	font-family: "Geist GPT", sans-serif;
	font-feature-settings: "calt" 1;
}
```

### Build

To build or customise the font yourself, see [CONTRIBUTING.md](.github/CONTRIBUTING.md#build).

## How it works

Geist GPT learns common word and phrase completions from English sentences and conversations. The compiler stores them as OpenType glyph substitution (`GSUB`) rules that display suggestions as you type without changing your text.

## Credits

Based on [Geist Regular](https://github.com/vercel/geist-font). Inspired by Shu Ding’s [Geist Mono Highlight](https://geist-mono-highlight.vercel.app/).

Geist GPT is an independent project and is not affiliated with Vercel or OpenAI.

## Licences

- Compiler, build scripts, tests and playground code — [MIT](LICENSE)
- Geist Regular and Geist GPT fonts — [SIL Open Font License 1.1](font/source/OFL.txt)
- Taskmaster-1 data — [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) · [Data credits](font/source/NOTICE.txt)
- [wordfreq](https://github.com/rspeer/wordfreq) English frequency data by Robyn Speer — [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)
