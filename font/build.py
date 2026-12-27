import argparse
import shutil
import tomllib
from io import BytesIO
from typing import TypedDict, cast

from fontTools.ttLib import TTFont

from compiler.corpus import (
    CACHE,
    completion_frequencies,
    mine,
    phrases,
    ranked,
    split,
    word_weights,
)
from compiler.font import POSTSCRIPT_NAME, ROOT, base_font, compile_font, web_font

OUTPUT = ROOT / "dist"


class SourceSettings(TypedDict):
    files: list[str]


class CompletionSettings(TypedDict):
    min_context_words: int
    max_context_words: int
    min_frequency: int
    min_confidence: float


class BudgetSettings(TypedDict):
    max_gsub_kb: int
    max_font_kb: int


class FontSettings(TypedDict):
    opacity: float


class Settings(TypedDict):
    source: SourceSettings
    completion: CompletionSettings
    budget: BudgetSettings
    font: FontSettings


def settings() -> Settings:
    """Load the font build settings."""
    return cast(Settings, tomllib.loads((ROOT / "config.toml").read_text()))


def sizes(data: bytes) -> dict[str, int]:
    """Return each font table’s size in bytes."""
    font = TTFont(BytesIO(data))
    assert font.reader is not None
    return {tag: entry.length for tag, entry in font.reader.tables.items()}


def fit(
    base: bytes,
    rules: dict[str, str],
    max_gsub_kb: int,
    max_font_kb: int,
    *,
    opacity: float = 0.5,
    frequencies: dict[str, int] | None = None,
    weights: dict[str, float] | None = None,
    preferred: dict[str, str] | None = None,
) -> tuple[bytes, dict[str, str]]:
    """Fit the highest-ranked rules within both size limits."""
    if max_gsub_kb < 0 or len(base) > max_font_kb * 1000:
        raise ValueError(f"Invalid limits. The base font needs {len(base)} bytes.")
    if not 0 < opacity <= 1:
        raise ValueError("Opacity must be greater than zero and at most one")
    ordered = list(rules.items())
    best = base
    low, high = 0, len(ordered)
    count = min(high, max(1, int(max_gsub_kb * 5)))
    expanding = True
    while low < high:
        data = compile_font(
            base,
            dict(ordered[:count]),
            opacity=opacity,
            frequencies=frequencies,
            weights=weights,
            preferred=preferred or (),
        )
        if (
            len(data) <= max_font_kb * 1000
            and sizes(data).get("GSUB", 0) <= max_gsub_kb * 1000
        ):
            best, low = data, count
        else:
            high = count - 1
            expanding = False
        count = min(count * 2, high) if expanding else (low + high + 1) // 2
    return best, dict(ordered[:low])


def main() -> None:
    """Train the model and write both fonts and their credits."""
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--version", default="0.0.0", help="Release version, e.g. 1.2.3"
    )
    args = parser.parse_args()
    try:
        base = base_font(args.version)
    except ValueError as error:
        parser.error(str(error))
    config = settings()
    train, _ = split(CACHE, **config["source"])
    preferred = phrases()
    weights = word_weights(train)
    candidates = mine(train, weights=weights, **config["completion"])
    rules = ranked(candidates, preferred, weights)
    frequencies = completion_frequencies(train, rules)
    data, _ = fit(
        base,
        rules,
        frequencies=frequencies,
        preferred=preferred,
        weights=weights,
        **config["budget"],
        **config["font"],
    )
    OUTPUT.mkdir(exist_ok=True)
    (OUTPUT / f"{POSTSCRIPT_NAME}.ttf").write_bytes(data)
    (OUTPUT / f"{POSTSCRIPT_NAME}.woff2").write_bytes(web_font(data))
    for name in ("OFL.txt", "NOTICE.txt"):
        shutil.copyfile(ROOT / "source" / name, OUTPUT / name)


if __name__ == "__main__":
    main()
