# geist-gpt

Geist GPT is a font that suggests what comes next as you type.

## Installation

```sh
npm install geist-gpt
```

## Usage

Import the stylesheet in your app entry point:

```js
import "geist-gpt/index.css";
```

Then apply the font and enable contextual alternates (`calt`):

```css
textarea,
[contenteditable="true"] {
  font-family: "Geist GPT", sans-serif;
  font-feature-settings: "calt" 1;
}
```

## Licences

- Geist GPT font — [SIL Open Font License 1.1](OFL.txt)
- Data credits — [NOTICE.txt](NOTICE.txt)
