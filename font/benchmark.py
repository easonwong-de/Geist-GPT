import argparse
from collections.abc import Sequence
from statistics import median, quantiles
from time import perf_counter_ns
from typing import TypedDict

import uharfbuzz as hb

from build import OUTPUT, settings, sizes
from compiler.corpus import CACHE, RUN, split
from compiler.font import POSTSCRIPT_NAME


class Metrics(TypedDict):
    visible_steps: int
    unexpected_changes: int
    positions: int
    shown: int
    correct: int
    useful_letters: int
    precision: float | None
    coverage: float | None
    correct_letters_per_1000: float | None
    errors_per_1000: float | None


class Timing(TypedDict):
    median_us: float
    p95_us: float


def shape(font: hb.Font, text: str, enabled: bool = True) -> hb.Buffer:
    """Shape text with optional contextual alternates."""
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(font, buf, {"calt": enabled})
    return buf


def preview(font: hb.Font, buf: hb.Buffer) -> str:
    """Read the suggestion at the end of a shaped buffer."""
    if not len(buf):
        return ""
    infos = buf.glyph_infos
    name = font.get_glyph_name(infos[-1].codepoint) or ""
    if name.startswith("preview."):
        return name[8:].replace("_", " ")
    if len(infos) > 1 and name in ("space", "uni00A0"):
        previous = font.get_glyph_name(infos[-2].codepoint) or ""
        if previous.startswith("preview._"):
            return previous.removeprefix("preview._").replace("_", " ")
    return ""


def evaluate(
    font: hb.Font, sentences: Sequence[str], min_context_words: int = 2
) -> Metrics:
    """Measure next-word predictions across held-out sentences."""
    shown = correct = useful = positions = changes = visible = 0
    chars = sum(map(len, sentences))
    for text in sentences:
        guesses = [""]
        for i, char in enumerate(text, 1):
            guess = preview(font, shape(font, text[:i]))
            if guess:
                visible += 1
            previous = guesses[-1]
            if (
                len(previous) > 1
                and previous.startswith(char.lower())
                and previous[1:] != guess
            ):
                changes += 1
            guesses.append(guess)
        for run in RUN.finditer(text):
            words = run[0].split()
            end = run.start() - 1
            for i, word in enumerate(words[:-1]):
                end += len(word) + 1
                if i + 1 < min_context_words:
                    continue
                positions += 1
                guess = guesses[end]
                if not guess.startswith(" "):
                    continue
                shown += 1
                next_word = guess[1:].split()[0]
                if next_word == words[i + 1].lower():
                    correct += 1
                    useful += len(next_word)
    return Metrics(
        visible_steps=visible,
        unexpected_changes=changes,
        positions=positions,
        shown=shown,
        correct=correct,
        useful_letters=useful,
        precision=correct / shown if shown else None,
        coverage=shown / positions if positions else None,
        correct_letters_per_1000=1000 * useful / chars if chars else None,
        errors_per_1000=1000 * (shown - correct) / chars if chars else None,
    )


def timing(font: hb.Font) -> dict[int, Timing]:
    """Measure shaping time in microseconds for each text length."""
    results = {}
    for length in (32, 256, 2048):
        text = ("We discussed the details yesterday. " * length)[
            : length - 19
        ] + " from around the wo"
        for _ in range(10):
            shape(font, text)
        times = []
        for _ in range(200):
            start = perf_counter_ns()
            shape(font, text)
            times.append((perf_counter_ns() - start) / 1000)
        results[length] = Timing(
            median_us=median(times), p95_us=quantiles(times, n=20)[18]
        )
    return results


def percentage(value: float | None) -> str:
    """Format a ratio or mark it as unavailable."""
    return "—" if value is None else f"{value:.1%}"


def main() -> None:
    """Print the benchmark table for the built fonts."""
    path = OUTPUT / f"{POSTSCRIPT_NAME}.ttf"
    woff2_path = OUTPUT / f"{POSTSCRIPT_NAME}.woff2"
    parser = argparse.ArgumentParser(
        description=f"Benchmark the built {path.name} font."
    )
    parser.parse_args()
    if not path.is_file():
        parser.error(f"{path.name} is missing. Run python build.py first.")
    if not woff2_path.is_file():
        parser.error(f"{woff2_path.name} is missing. Run python build.py first.")

    data = path.read_bytes()
    woff2_size = woff2_path.stat().st_size
    font = hb.Font(hb.Face(data))
    config = settings()
    _, test = split(CACHE, **config["source"])
    metrics = evaluate(font, test, config["completion"]["min_context_words"])
    latency = timing(font)[256]["median_us"]
    gsub = sizes(data).get("GSUB", 0)

    print("| Metric | Value |")
    print("| --- | ---: |")
    print(f"| GSUB/TTF size | {gsub / 1000:,.1f} KB / {len(data) / 1000:,.1f} KB |")
    print(f"| WOFF2 size | {woff2_size / 1000:,.1f} KB |")
    print(f"| Precision | {percentage(metrics['precision'])} |")
    print(f"| Coverage | {percentage(metrics['coverage'])} |")
    print(f"| Median shaping time | {latency:.1f} µs |")
    print(f"| Evaluation samples | {len(test):,} |")
    print()
    print(
        "[Metric definitions](https://github.com/easonwong-de/Geist-GPT/blob/main/.github/CONTRIBUTING.md#benchmark)"
    )


if __name__ == "__main__":
    main()
