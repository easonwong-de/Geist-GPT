## Build

> [!TIP]
> Use Python 3.12 or later.

Set up a virtual environment and build the font.

```sh
cd font
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python build.py
```

Find both fonts (TTF and WOFF2), the licence and credits in `font/dist/`.

## Customise

Add one phrase per line to [font/source/phrases.txt](font/source/phrases.txt). Use 1–8 words followed by the word you want the font to suggest.

Edit [font/config.toml](font/config.toml) to choose training data, adjust how suggestions appear and set size limits.

| Section        | Setting             | Current value | Effect                                                  |
| -------------- | ------------------- | ------------- | ------------------------------------------------------- |
| `[source]`     | `files`             | `[]`          | Additional UTF-8 text files, one sentence per line      |
| `[font]`       | `opacity`           | `0.5`         | Completion opacity                                      |
| `[completion]` | `min_context_words` | `2`           | Minimum context length for mining (1–8 words)           |
| `[completion]` | `max_context_words` | `5`           | Maximum context length for mining (1–8 words)           |
| `[completion]` | `min_frequency`     | `4`           | Minimum occurrences of a mined entry                    |
| `[completion]` | `min_confidence`    | `0.65`        | Minimum share of times a mined word follows its context |
| `[budget]`     | `max_gsub_kb`       | `1050`        | Maximum substitution table size in KB                   |
| `[budget]`     | `max_font_kb`       | `2100`        | Maximum font size in KB                                 |

Rebuild to apply changes.

```sh
python build.py
```

## Test

Run the test suite.

```sh
python -m pytest -q
```

Test suggestion visibility and caret position in a browser.

```sh
python -m playwright install --only-shell chromium firefox webkit
python tests/browser.py
```

Check Core Text and TextKit 2 on macOS.

```sh
swift tests/coretext.swift
```

## Benchmark

Measure font and GSUB sizes, precision, coverage and shaping time for the built font.

```sh
python benchmark.py
```

| Metric              | Description                                                                                           |
| ------------------- | ----------------------------------------------------------------------------------------------------- |
| GSUB/TTF size       | OpenType `GSUB` table size and total size of `GeistGPT-Regular.ttf` in KB                             |
| WOFF2 size          | Total size of `GeistGPT-Regular.woff2` in KB                                                          |
| Precision           | Share of shown next-word suggestions that match the expected word                                     |
| Coverage            | Share of evaluated word boundaries where a suggestion is shown                                        |
| Median shaping time | Median HarfBuzz shaping time across 200 runs on a 256-character string (after 10 warm-up runs), in µs |
| Evaluation samples  | Number of held-out sentences used to compute precision and coverage                                   |

## Playground

### Develop

Start the local development server with Bun.

```sh
cd playground
bun install
bun run dev
```

Open <http://localhost:3000>. It uses your local build in `font/dist/` when available, or falls back to the latest npm release.

### Deploy

Build and publish the static export to your server.

```sh
#!/usr/bin/env bash
set -euo pipefail

site=/path/to/site
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT

git clone --depth 1 --branch main https://github.com/easonwong-de/Geist-GPT.git "$work/repo"
cd "$work/repo/playground"
bun install --frozen-lockfile
bun run build

test -s out/index.html
find "$site" -mindepth 1 -delete
cp -a out/. "$site/"
```

## Release

Run [Release font](https://github.com/easonwong-de/Geist-GPT/actions/workflows/release.yml) with a version such as `1.2.3`.
