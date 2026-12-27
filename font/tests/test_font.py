from io import BytesIO
from pathlib import Path

import pytest
import uharfbuzz as hb
from fontTools.ttLib import TTFont

from benchmark import evaluate, preview, shape
from build import fit, sizes
from compiler.corpus import (
    Turn,
    completion_frequencies,
    dialogue_turns,
    mine,
    phrases,
    ranked,
    split,
    word_weights,
)
from compiler.font import base_font, compile_font, expand


def verify(
    font: hb.Font, rules: dict[str, str], frequencies: dict[str, int] | None = None
) -> int:
    """Check every preview and its effect on text width."""
    states = expand(rules, frequencies)
    for prefix, tail in states.items():
        expected = tail.lstrip() if prefix.endswith(" ") else tail
        buf = shape(font, prefix)
        if preview(font, buf) != expected:
            raise ValueError(f"Unexpected preview for {prefix!r}")
        plain = shape(font, prefix, False)
        if sum(p.x_advance for p in buf.glyph_positions) != sum(
            p.x_advance for p in plain.glyph_positions
        ):
            raise ValueError(f"Width changed for {prefix!r}")
    return len(states)


@pytest.fixture(scope="module")
def base() -> bytes:
    """Build the shared base font."""
    return base_font()


@pytest.fixture(scope="module")
def rules() -> dict[str, str]:
    """Mine a small set of predictable phrase rules."""
    sentences = [
        "You are absolutely right.",
        "You're absolutely right.",
        "Looking forward to hearing.",
        "As a matter of fact.",
        "More or less.",
    ]
    candidates = []
    for sentence in sentences:
        size = len(sentence.split()) - 1
        candidates.extend(mine([sentence], size, size, 1, 1))
    return ranked(candidates)


@pytest.fixture(scope="module")
def data(base: bytes, rules: dict[str, str]) -> bytes:
    """Compile the shared test font."""
    return compile_font(base, rules)


@pytest.fixture(scope="module")
def font(data: bytes) -> hb.Font:
    """Load the test font in HarfBuzz."""
    return hb.Font(hb.Face(data))


@pytest.mark.parametrize(
    ("text", "tail"),
    [
        ("you are absolutely", " right"),
        ("You are absolutely ", "right"),
        ("you are absolutely\u00a0", "right"),
        ("you are absolutely r ", ""),
        ("you are absolutely !", ""),
        ("Indeed, YOU ARE ABSOLUTELY R", "IGHT"),
        ("YOU ARE ABSOLUTELY ", "RIGHT"),
        ("You are absolutely R", "ight"),
        ("you are absolutely rig", "ht"),
        ("you are absolutely right", ""),
        ("you are absolutely wrong", ""),
        ("you are absolutely.", ""),
        ("you are absolutely! and more", " or less"),
        ("you are absolutely! and more.", ""),
        ("you are absolutely  ", ""),
        ("bayou are absolutely", ""),
        ("4you are absolutely", ""),
        ("_you are absolutely", ""),
        ("you’re absolutely", " right"),
        ("looking forward to", " hearing"),
        ("as a matter of", " fact"),
    ],
)
def test_completion(font: hb.Font, text: str, tail: str) -> None:
    """Check the preview, glyph count and total advance."""
    buf = shape(font, text)
    assert preview(font, buf) == tail
    plain = shape(font, text, False)
    assert preview(font, plain) == ""
    assert sum(p.x_advance for p in buf.glyph_positions) == sum(
        p.x_advance for p in plain.glyph_positions
    )
    assert len(buf.glyph_infos) == len(text) + int(bool(tail))


def test_unicode_word_boundaries(base: bytes) -> None:
    """Keep suggestions outside words written in other scripts."""
    font = hb.Font(hb.Face(compile_font(base, {"h": "ave"})))
    assert font.get_nominal_glyph(ord("ö"))
    for prefix in ("ö", "o\u0308", "我", "Ж", "ñ"):
        assert preview(font, shape(font, prefix + "h")) == ""
        assert preview(font, shape(font, prefix + " h")) == "ave"
    assert preview(font, shape(font, "—h")) == "ave"


@pytest.mark.parametrize("ending", ["\n", "\r", "\r\n", "\u2028", "\u2029"])
def test_line_break_preserves_preview(font: hb.Font, ending: str) -> None:
    """Preserve previews across supported line endings."""
    for text in ("y", "you", "you ", "you ar"):
        assert preview(font, shape(font, text))
        for last in ("", "you ar"):
            buf = shape(font, text + ending + last)
            expected = (
                shape(font, text).glyph_infos + shape(font, ending + last).glyph_infos
            )
            assert [g.codepoint for g in buf.glyph_infos] == [
                g.codepoint for g in expected
            ]


def test_evaluate_requires_next_word(font: hb.Font) -> None:
    """Exclude sentence endings from prediction counts."""
    sentences = [
        "You are absolutely",
        "You are absolutely. You are absolutely right.",
        "You are absolutely wrong.",
    ]
    metrics = evaluate(font, sentences, min_context_words=3)
    assert metrics["positions"] == metrics["shown"] == 2
    assert metrics["precision"] == 0.5
    assert metrics["coverage"] == 1


def test_all_states(font: hb.Font, rules: dict[str, str]) -> None:
    """Verify all expanded states in the compiled font."""
    assert verify(font, rules) > 0


def test_subset_and_colour(data: bytes) -> None:
    """Check the subset, metadata and preview opacity."""
    font = TTFont(BytesIO(data))
    assert font["name"].getDebugName(1) == "Geist GPT"
    assert font["name"].getDebugName(4) == "Geist GPT Regular"
    assert font["name"].getDebugName(6) == "GeistGPT-Regular"
    for field in (0, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19):
        assert font["name"].getDebugName(field)
    cmap = font.getBestCmap()
    assert cmap is not None
    assert set(range(32, 127)) <= set(cmap)
    assert 0x4E00 not in cmap
    assert font["COLR"].version == 1
    for record in font["COLR"].table.BaseGlyphList.BaseGlyphPaintRecord:
        assert font["glyf"][record.BaseGlyph].numberOfContours == 0
        assert record.Paint.Paint.Alpha == 0.5
        assert record.Paint.Paint.PaletteIndex == 0xFFFF


def test_priority_and_shared_suffix(base: bytes) -> None:
    """Prefer longer contexts that share a suffix."""
    rules = {
        "my first ": "bright",
        "the other ": "right",
        "another the other ": "side",
    }
    font = hb.Font(hb.Face(compile_font(base, rules)))
    assert preview(font, shape(font, "another the other")) == " side"
    assert preview(font, shape(font, "my first b")) == "right"
    assert preview(font, shape(font, "the other ")) == "right"
    assert verify(font, rules) > 10


def test_completion_from_first_letter(base: bytes) -> None:
    """Suggest a phrase from its first letter."""
    font = hb.Font(hb.Face(compile_font(base, {"a little ": "more"})))
    assert preview(font, shape(font, "a")) == " little more"
    assert preview(font, shape(font, "a little")) == " more"
    assert preview(font, shape(font, "a little ")) == "more"


def test_word_prefixes(base: bytes) -> None:
    """Complete words only at valid boundaries."""
    sentences = ["Have"] * 4 + ["help"] * 3 + ["hello"] * 2 + ["hello!"]
    rules = ranked(mine(sentences, 0, 0, 2, 0))
    font = hb.Font(hb.Face(compile_font(base, rules)))
    assert preview(font, shape(font, "h")) == "ave"
    assert preview(font, shape(font, "H")) == "ave"
    assert preview(font, shape(font, "say h")) == "ave"
    assert preview(font, shape(font, "hell")) == "o"
    assert preview(font, shape(font, "hello")) == ""
    assert preview(font, shape(font, "h ")) == ""
    assert preview(font, shape(font, "_h")) == ""
    assert preview(font, shape(font, "ah")) == ""
    assert verify(font, rules) == len(rules)


def test_prefix_thresholds(base: bytes) -> None:
    """Apply frequency and confidence thresholds to prefixes."""
    sentences = ["hot", "hat", "hat", "hit"]
    rules = ranked(mine(sentences, 0, 0, 2, 0.6))
    assert rules == {"ha": "t"}
    font = hb.Font(hb.Face(compile_font(base, rules)))
    assert preview(font, shape(font, "h")) == ""
    assert preview(font, shape(font, "ha")) == "t"


def test_word_and_phrase_frequency(base: bytes) -> None:
    """Extend a word only when its continuation is reliable."""
    sentences = ["have fun"] * 3 + ["happy days"] * 2
    rules = ranked(mine(sentences, 0, 1, 1, 0))
    counts = completion_frequencies(sentences, rules)
    assert counts["have"] == 3
    assert counts["have fun"] == 3
    sentences.extend(["Have dinner", "Have lunch"])
    counts = completion_frequencies(sentences, rules)
    font = hb.Font(hb.Face(compile_font(base, rules, frequencies=counts)))
    assert preview(font, shape(font, "h")) == "ave"
    assert preview(font, shape(font, "have")) == " fun"
    assert preview(font, shape(font, "have ")) == "fun"


def test_contextual_words_and_boundaries(base: bytes) -> None:
    """Use preceding words to resolve ambiguous prefixes."""
    sentences = (
        ["work at home"] * 8
        + ["I would like"] * 5
        + ["I work here"] * 2
        + ["the first"] * 4
        + ["the last"] * 3
        + ["they have"] * 6
    )
    rules = ranked(mine(sentences, 0, 3, 2, 0))
    counts = completion_frequencies(sentences, rules)
    font = hb.Font(hb.Face(compile_font(base, rules, frequencies=counts)))
    assert preview(font, shape(font, "wo")).startswith("rk")
    assert preview(font, shape(font, "I wo")).startswith("uld")
    assert preview(font, shape(font, "the")) == " first"
    assert preview(font, shape(font, "the ")) == "first"
    assert preview(font, shape(font, "they")) == " have"


def test_context_can_complete_a_word_before_a_shared_next_word(base: bytes) -> None:
    """Allow context to change a word completion into a new word."""
    sentences = ["american food"] * 5 + ["I am looking"] * 3
    rules = ranked(mine(sentences, 0, 2, 2, 0))
    counts = completion_frequencies(sentences, rules)
    font = hb.Font(hb.Face(compile_font(base, rules, frequencies=counts)))
    assert preview(font, shape(font, "am")).startswith("erican")
    assert preview(font, shape(font, "I am")) == " looking"
    assert preview(font, shape(font, "I am ")) == "looking"


def test_contractions_and_capitals(base: bytes) -> None:
    """Match apostrophe variants and preserve capitalisation."""
    sentences = ["don't", "Wouldn’t", "they're", "hello"] * 2
    rules = ranked(mine(sentences, 0, 0, 2, 0))
    font = hb.Font(hb.Face(compile_font(base, rules)))
    for text, tail in [
        ("H", "ello"),
        ("Hel", "lo"),
        ("HEL", "LO"),
        ("don", "'t"),
        ("Don'", "t"),
        ("DON’", "T"),
        ("wouldn", "'t"),
        ("they'", "re"),
        ("They’r", "e"),
        ("THEY'R", "E"),
    ]:
        buf = shape(font, text)
        assert preview(font, buf) == tail
        assert preview(font, shape(font, text, False)) == ""
        assert buf.glyph_positions[-1].x_advance == 0


def test_nearest_prefix_fallback(base: bytes) -> None:
    """Fall back to the nearest matching prefix."""
    rules = {"quic": "k", "and ": "quick", "try ": "quickly", "and try ": "quick"}
    states = expand(rules)
    assert "and quic" not in states
    assert states["and try quic"] == "k"
    font = hb.Font(hb.Face(compile_font(base, rules)))
    assert preview(font, shape(font, "and quic")) == "k"
    assert preview(font, shape(font, "try quic")) == "kly"
    assert preview(font, shape(font, "and try quic")) == "k"


@pytest.mark.parametrize(("gsub", "ttf"), [(5, 256), (256, 8), (0, 256)])
def test_budget(base: bytes, gsub: int, ttf: int) -> None:
    """Keep the compiled font within both size limits."""
    sentences = [f"test {letter} example{letter}" for letter in "abcdefghijklmnopqrst"]
    rules = ranked(mine(sentences, 2, 2, 1, 1))
    ttf += len(base) // 1000
    data, selected = fit(base, rules, gsub, ttf)
    assert sizes(data).get("GSUB", 0) <= gsub * 1024
    assert len(data) <= ttf * 1024
    assert len(selected) < len(rules)
    assert bool(selected) == bool(gsub)


def test_invalid_budget(base: bytes, rules: dict[str, str]) -> None:
    """Reject invalid font size limits."""
    with pytest.raises(ValueError):
        fit(base, rules, 64, 1)


def test_mining() -> None:
    """Filter mined candidates by confidence."""
    sentences = ["you are right", "you are right", "you are wrong", "you are."]
    candidates = mine(sentences, 2, 4, 2, 0.5)
    assert ranked(candidates) == {"you are ": "right"}
    assert mine(sentences, 2, 4, 2, 0.6) == []


def test_large_dictionary(base: bytes) -> None:
    """Split large dictionaries across substitution tables."""
    from itertools import islice, product
    from string import ascii_lowercase

    words = islice(product(ascii_lowercase, repeat=3), 1300)
    rules = {"test " + "".join(chars) + " ": "right" for chars in words}
    data = compile_font(base, rules)
    assert sizes(data)["GSUB"] > 65535
    font = hb.Font(hb.Face(data))
    for prefix in list(rules)[::50]:
        context = prefix.rstrip()
        assert preview(font, shape(font, context)) == " right"
        assert preview(font, shape(font, context + " r")) == "ight"
        assert preview(font, shape(font, context + " right.")) == ""


def test_reproducibility(base: bytes, data: bytes, rules: dict[str, str]) -> None:
    """Produce identical bytes from identical inputs."""
    assert compile_font(base, rules) == data


def test_release_version() -> None:
    """Encode the release version in font metadata."""
    data = compile_font(base_font("1.2.13"), {"you are absolutely ": "right"})
    font = TTFont(BytesIO(data))
    assert font["head"].fontRevision == pytest.approx(1.0213, abs=1 / 65536)
    assert font["name"].getDebugName(3) == "1.2.13;GeistGPT-Regular"
    assert font["name"].getDebugName(5) == "Version 1.0213; 1.2.13"


@pytest.mark.parametrize(
    "version", ["v1.2.3", "1.2", "1.02.3", "1.0.100", "32768.0.0", "1.2.3/other"]
)
def test_invalid_version(version: str) -> None:
    """Reject malformed or unsupported versions."""
    with pytest.raises(ValueError):
        base_font(version)


def test_trailing_space_is_preserved(font: hb.Font) -> None:
    """Keep the typed space after the preview glyph."""
    buf = shape(font, "you are absolutely ")
    names = [font.get_glyph_name(info.codepoint) for info in buf.glyph_infos]
    assert names[-3:] == ["y", "preview._right", "space"]
    assert buf.glyph_infos[-2].cluster == buf.glyph_infos[-3].cluster


def test_single_word_context(base: bytes) -> None:
    """Learn a suggestion from one preceding word."""
    rules = ranked(mine(["Thank you again", "Thank you kindly"], 1, 2, 2, 0.65))
    assert rules == {"thank ": "you"}
    font = hb.Font(hb.Face(compile_font(base, rules)))
    assert preview(font, shape(font, "Thank ")) == "you"
    assert preview(font, shape(font, "thank y")) == "ou"
    assert preview(font, shape(font, "outthank ")) == ""


def test_combined_corpus(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Combine and deduplicate all sentence sources."""
    import bz2

    corpus = tmp_path / "corpus.tsv.bz2"
    corpus.write_bytes(bz2.compress(b"1\teng\tThank you.\n"))
    extra = tmp_path / "extra.txt"
    extra.write_text("thank YOU!\nThank you again.\n\n")
    monkeypatch.setattr("compiler.corpus.taskmaster", lambda: ["See you soon."])
    train, test = split(corpus, [extra])
    assert sorted(train + test) == ["See you soon.", "Thank you again.", "Thank you."]


@pytest.mark.parametrize("winner", ["welcome", "absolutely right"])
def test_observed_frequency_resolves_shared_prefixes(base: bytes, winner: str) -> None:
    """Resolve shared prefixes using observed frequencies."""
    rules = {"you are absolutely ": "right", "you are ": "welcome"}
    corpus = [
        "You are welcome!",
        "You are absolutely right.",
        "They say you are " + winner,
        "If you are welcoming people, wave.",
        "If you are absolutely rightward, stop.",
    ]
    counts = completion_frequencies(corpus, rules)
    assert counts["you are " + winner] == 2
    assert counts["you are welcome"] + counts["you are absolutely right"] == 3
    assert counts["you are"] == 5
    font = hb.Font(hb.Face(compile_font(base, rules, frequencies=counts)))
    continuation = "bsolutely" if winner == "welcome" else "bsolutely right"
    for text, expected in [
        ("y", "ou"),
        ("you", " are"),
        ("you ", "are"),
        ("You ar", "e"),
        ("Yes, you are", " " + winner),
        ("you are ", winner),
        ("you are a", continuation),
        ("you are w", "elcome"),
        ("you are absolutely ", "right"),
        ("you are welcome", ""),
    ]:
        assert preview(font, shape(font, text)) == expected
    assert verify(font, rules, counts) > 20


def test_equal_frequency_uses_rule_priority(base: bytes) -> None:
    """Break frequency ties in rule order."""
    rules = {"you are absolutely ": "right", "you are ": "welcome"}
    font = hb.Font(hb.Face(compile_font(base, rules)))
    assert preview(font, shape(font, "you ar")) == "e absolutely right"
    assert preview(font, shape(font, "you are ")) == "absolutely right"
    assert preview(font, shape(font, "you are wel")) == "come"
    assert preview(font, shape(font, "bayou ar")) == ""


def test_empty_corpus(base: bytes) -> None:
    """Return the base font when training yields no rules."""
    rules = ranked(mine([], 2, 5, 4, 0.65))
    assert rules == {}
    assert compile_font(base, rules) == base


def test_only_observed_entries_survive() -> None:
    """Exclude unobserved completions."""
    sentences = ["birds fly south", "birds fly south", "birds fly north"]
    assert ranked(mine(sentences, 2, 2, 2, 0.65)) == {"birds fly ": "south"}
    assert ranked(mine(sentences, 2, 2, 3, 0.65)) == {}


def test_phrase_priority(base: bytes) -> None:
    """Rank custom phrases ahead of mined rules."""
    preferred = phrases()
    candidates = mine(["you are absolutely correct"] * 5, 3, 3, 4, 0.65)
    combined = ranked(candidates, preferred)
    assert combined["you are absolutely "] == "right"
    assert list(combined)[: len(preferred)] == list(preferred)
    font = hb.Font(hb.Face(compile_font(base, combined)))
    assert preview(font, shape(font, "you are absolutely")) == " right"


def test_custom_entries_win_shared_prefixes(tmp_path: Path, base: bytes) -> None:
    """Prefer custom matches until the typed prefix diverges."""
    path = tmp_path / "phrases.txt"
    path.write_text("hello\nsee you soon\n")
    preferred = phrases(path)
    train = ["help", "see the stars", "see you somewhere else"] * 100
    rules = ranked(mine(train, 0, 3, 4, 0), preferred)
    counts = completion_frequencies(train, rules)
    data = compile_font(base, rules, frequencies=counts, preferred=preferred)
    font = hb.Font(hb.Face(data))
    assert preview(font, shape(font, "hel")) == "lo"
    assert preview(font, shape(font, "see")) == " you"
    assert preview(font, shape(font, "see you s")) == "oon"
    assert preview(font, shape(font, "see you som")) == "ewhere else"


def test_phrase_validation(tmp_path: Path) -> None:
    """Validate phrase syntax and reject duplicate contexts."""
    path = tmp_path / "phrases.txt"
    path.write_text("You’re welcome\n\nI don’t\n")
    assert phrases(path) == {"you're ": "welcome", "i ": "don't"}
    path.write_text("see you soon\nsee you tomorrow")
    with pytest.raises(ValueError, match="duplicate context"):
        phrases(path)
    path.write_text("hello!")
    with pytest.raises(ValueError, match="invalid phrase"):
        phrases(path)


def test_single_word_entries(tmp_path: Path, base: bytes) -> None:
    """Compile individual words alongside phrases."""
    path = tmp_path / "phrases.txt"
    path.write_text("Hello\nHelp\nHello there\nYou’re\n")
    rules = ranked([], phrases(path))
    counts = completion_frequencies(["Help", "Help", "Hello there"], rules)
    font = hb.Font(hb.Face(compile_font(base, rules, frequencies=counts)))
    assert preview(font, shape(font, "h")) == "elp"
    assert preview(font, shape(font, "hel")) == "p"
    assert preview(font, shape(font, "hell")) == "o there"
    assert preview(font, shape(font, "hello")) == " there"
    assert preview(font, shape(font, "help")) == ""
    assert preview(font, shape(font, "you")) == "'re"
    path.write_text("I")
    assert compile_font(base, phrases(path)) == base


def test_dialogue_boundaries() -> None:
    """Separate customer text at annotated dialogue spans."""
    turns: list[Turn] = [
        {
            "speaker": "USER",
            "text": "Meet at London Bridge tomorrow.",
            "segments": [{"start_index": 8, "end_index": 21}],
        },
        {"speaker": "ASSISTANT", "text": "Order placed."},
        {"speaker": "USER", "text": "Sounds good."},
    ]
    assert list(dialogue_turns([{"utterances": turns}])) == [
        "Meet at",
        "tomorrow",
        "Sounds good",
    ]


def test_english_word_frequencies() -> None:
    """Compare English frequencies independently of capitalisation."""
    words = "berries berber information quail"
    weights = word_weights([words])
    assert weights == word_weights([words.upper()])
    assert weights["berries"] > weights["berber"]
    assert weights["information"] > weights["quail"]


def test_word_alternatives_and_fallback(base: bytes) -> None:
    """Prefer familiar alternatives while retaining rare completions."""
    sentences = (
        ["Berber language"] * 21
        + ["berries"] * 11
        + ["tuberculosis"] * 16
        + ["tube"] * 15
        + ["zephyr"] * 4
    )
    weights = word_weights(sentences)
    candidates = mine(sentences, 0, 2, 4, 0.01, weights)
    rules = ranked(candidates, weights=weights)
    counts = completion_frequencies(sentences, rules)
    data = compile_font(base, rules, frequencies=counts, weights=weights)
    font = hb.Font(hb.Face(data))
    assert preview(font, shape(font, "tub")) == "e"
    assert preview(font, shape(font, "ber")) == "ries"
    assert preview(font, shape(font, "berb")) == "er language"
    assert preview(font, shape(font, "berber")) == " language"
    assert preview(font, shape(font, "zep")) == "hyr"


def test_mined_phrases_from_one_letter(base: bytes) -> None:
    """Follow a mined phrase from the first letter."""
    sentences = ["I would like"] * 8 + ["I want"] * 9 + ["in"] * 12
    rules = ranked(mine(sentences, 0, 3, 4, 0.01))
    counts = completion_frequencies(sentences, rules)
    font = hb.Font(hb.Face(compile_font(base, rules, frequencies=counts)))
    for prefix, tail in [
        ("i", " would like"),
        ("I ", "would like"),
        ("i w", "ould like"),
        ("i would", " like"),
        ("i wa", "nt"),
    ]:
        assert preview(font, shape(font, prefix)) == tail


def test_phrase_continuations(base: bytes) -> None:
    """Extend a phrase when the training data supports it."""
    sentences = (
        ["What do you think"] * 5
        + ["What do you want"] * 8
        + ["Would you like to"] * 5
        + ["Would you like coffee"] * 8
    )
    rules = phrases()
    counts = completion_frequencies(sentences, rules)
    font = hb.Font(hb.Face(compile_font(base, rules, frequencies=counts)))
    assert preview(font, shape(font, "what do")) == " you think"
    assert preview(font, shape(font, "would you")) == " like to"
