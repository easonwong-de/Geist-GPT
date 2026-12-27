import bz2
import json
import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator, Mapping
from hashlib import sha256
from math import sqrt
from pathlib import Path
from typing import NotRequired, TypedDict
from urllib.request import urlopen

from wordfreq import get_frequency_dict

from compiler.font import ROOT

URL = "https://downloads.tatoeba.org/exports/per_language/eng/eng_sentences_CC0.tsv.bz2"
CACHE = ROOT / ".cache/eng.tsv.bz2"
DIALOGUE = ROOT / ".cache/woz-dialogs.json"
DIALOGUE_URL = (
    "https://raw.githubusercontent.com/google-research-datasets/Taskmaster/"
    "d92cb6af3005f1dc09c39e75e7daf4a04905e00b/TM-1-2019/woz-dialogs.json"
)
DIALOGUE_SHA256 = "cd3bc4e968487315d412c044d30af2bf0a4b33c3ef8b74c589f1e1fa832bf72f"
PHRASE_WEIGHT = 12
PHRASES = ROOT / "source/phrases.txt"
WORD = r"[a-z]+(?:'[a-z]+)*"
RUN = re.compile(
    rf"(?<![\w\x27]){WORD}(?: {WORD})*(?![\w\x27])", re.IGNORECASE | re.ASCII
)


type Candidate = tuple[str, str, int, float]


class Segment(TypedDict):
    start_index: int
    end_index: int


class Turn(TypedDict):
    speaker: str
    text: str
    segments: NotRequired[list[Segment]]


class Dialogue(TypedDict):
    utterances: list[Turn]


def phrases(path: Path = PHRASES) -> dict[str, str]:
    """Validate custom entries and map their prefixes to completions."""
    rules = {}
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        entry = " ".join(line.lower().replace("’", "'").split())
        if not entry:
            continue
        context, _, word = entry.rpartition(" ")
        if len(word) > 16 or not re.fullmatch(rf"(?:{WORD} ){{0,8}}{WORD}", entry):
            raise ValueError(f"{path}:{number}: invalid phrase {entry!r}")
        prefix = context + " " if context else word
        if prefix in rules:
            raise ValueError(f"{path}:{number}: duplicate context {prefix.rstrip()!r}")
        rules[prefix] = word if context else ""
    return rules


def dialogue_turns(dialogues: Iterable[Dialogue]) -> Iterator[str]:
    """Yield customer text between annotated spans."""
    for dialogue in dialogues:
        for turn in dialogue["utterances"]:
            if turn["speaker"] != "USER":
                continue
            text = list(turn["text"])
            for segment in turn.get("segments", []):
                start, end = segment["start_index"], segment["end_index"]
                text[start:end] = "." * (end - start)
            for part in re.split(r"\.+", "".join(text)):
                if part.strip():
                    yield part.strip()


def taskmaster() -> Iterator[str]:
    """Fetch and verify Taskmaster dialogues before reading customer turns."""
    if DIALOGUE.exists():
        data = DIALOGUE.read_bytes()
    else:
        with urlopen(DIALOGUE_URL, timeout=90) as response:
            data = response.read()
    if sha256(data).hexdigest() != DIALOGUE_SHA256:
        raise ValueError(f"Unexpected Taskmaster-1 checksum for {DIALOGUE}")
    if not DIALOGUE.exists():
        DIALOGUE.parent.mkdir(exist_ok=True)
        DIALOGUE.write_bytes(data)
    yield from dialogue_turns(json.loads(data))


def sentences_from(path: Path, files: Iterable[str | Path]) -> Iterator[str]:
    """Read English sentences from the corpus, dialogues and extra files."""
    if not path.exists() and path == CACHE:
        path.parent.mkdir(exist_ok=True)
        with urlopen(URL, timeout=60) as response:
            data = response.read()
        bz2.decompress(data)
        path.write_bytes(data)
    with bz2.open(path, "rt", encoding="utf-8") as rows:
        for row in rows:
            _, language, text, *_ = row.split("\t")
            if language == "eng":
                yield text
    yield from taskmaster()
    for name in files:
        with (ROOT / name).open(encoding="utf-8") as rows:
            yield from rows


def split(path: Path, files: Iterable[str | Path] = ()) -> tuple[list[str], list[str]]:
    """Deduplicate sentences and split them consistently by hash."""
    sentences: dict[str, str] = {}
    for line in sentences_from(path, files):
        text = " ".join(line.replace("’", "'").split())
        key = text.lower().rstrip(".!?")
        if key:
            sentences.setdefault(key, text)
    train: list[str] = []
    test: list[str] = []
    for key, text in sentences.items():
        bucket = sha256(key.encode()).digest()[0] % 10
        (test if bucket == 0 else train).append(text)
    return train, test


def word_weights(sentences: Iterable[str]) -> dict[str, float]:
    """Estimate the chance of seeing each word in an English sample of this size."""
    frequencies = get_frequency_dict("en", wordlist="large")
    floor = min(frequencies.values())
    counts = Counter(
        word
        for line in sentences
        for run in RUN.findall(line.lower().replace("’", "'"))
        for word in run.split()
    )
    size = counts.total()
    return {word: 1 - (1 - frequencies.get(word, floor)) ** size for word in counts}


def word_prefixes(options: Counter[str]) -> Iterator[tuple[str, Counter[str]]]:
    """Include completed words in the vote from the first letter."""
    prefixes: defaultdict[str, Counter[str]] = defaultdict(Counter)
    for word, hits in options.items():
        for i in range(1, len(word)):
            prefixes[word[:i]][word[i:]] += hits
    for prefix, tails in prefixes.items():
        tails[""] = options[prefix]
        yield prefix, tails


def mine(
    sentences: Iterable[str],
    min_context_words: int,
    max_context_words: int,
    min_frequency: int,
    min_confidence: float,
    weights: Mapping[str, float] | None = None,
) -> list[Candidate]:
    """Find word and phrase completions that meet the training thresholds."""
    if not 0 <= min_context_words <= max_context_words <= 8:
        raise ValueError("Choose a context length between 0 and 8 words")
    if min_frequency < 1 or not 0 <= min_confidence <= 1:
        raise ValueError("Invalid frequency or confidence")
    counts: defaultdict[str, Counter[str]] = defaultdict(Counter)
    for text in sentences:
        for run in RUN.findall(text.lower().replace("’", "'")):
            words = run.split()
            for end in range(min_context_words, len(words) + 1):
                word = words[end] if end < len(words) else ""
                if len(word) > 16:
                    word = ""
                for size in range(min_context_words, min(end, max_context_words) + 1):
                    context = " ".join(words[end - size : end])
                    if len(context) <= 48:
                        counts[context + " " if context else ""][word] += 1
    candidates: list[Candidate] = []

    def consider(context: str, options: Counter[str]) -> None:
        """Keep the strongest eligible continuation for this context."""
        total = options.total()
        if weights and " " not in context:
            minimum = max(min_frequency, min_confidence * total)
            scores = {
                tail: hits * weights.get(context + tail, 1)
                for tail, hits in options.items()
                if tail and hits >= minimum
            }
            scores[""] = options[""]
            word = max(scores, key=scores.__getitem__)
            hits = options[word]
        else:
            word, hits = options.most_common(1)[0]
        if not word and context.endswith(" ") and len(options) > 1:
            word, hits = options.most_common(2)[1]
        confidence = hits / total
        if word and hits >= min_frequency and confidence >= min_confidence:
            candidates.append((context, word, hits, confidence))

    for context, options in counts.items():
        if context:
            consider(context, options)
        if (
            min_context_words == 0
            and context.count(" ") <= 1
            and options.total() >= min_frequency
        ):
            for prefix, tails in word_prefixes(options):
                consider(context + prefix, tails)
    return candidates


def completion_frequencies(
    sentences: Iterable[str], rules: Mapping[str, str]
) -> Counter[str]:
    """Count complete entries and their word boundaries in the training data."""
    entries = set()
    for prefix, tail in rules.items():
        entry = prefix + tail
        entries.add(entry)
        if prefix.endswith(" "):
            entries.update(entry[:i] for i, char in enumerate(entry) if char == " ")
    lengths = sorted({entry.count(" ") + 1 for entry in entries})
    frequencies: Counter[str] = Counter()
    for sentence in sentences:
        for run in RUN.findall(sentence.lower().replace("’", "'")):
            words = run.split()
            for size in lengths:
                if size > len(words):
                    break
                for start in range(len(words) - size + 1):
                    entry = " ".join(words[start : start + size])
                    if entry in entries:
                        frequencies[entry] += 1
    return frequencies


def ranked(
    candidates: Iterable[Candidate],
    preferred: dict[str, str] | None = None,
    weights: Mapping[str, float] | None = None,
) -> dict[str, str]:
    """Place custom entries first and rank learned rules by value per byte."""
    preferred = preferred or {}
    scored = []
    for context, word, hits, confidence in candidates:
        if context in preferred:
            continue
        cost: float = len(context) * 4 + 56
        if context.endswith(" "):
            cost *= (1 + sqrt(len(word))) / PHRASE_WEIGHT
        if weights and " " not in context:
            score = 4 * hits * weights.get(context + word, 1) / cost
        else:
            score = hits * confidence * sqrt(len(word)) / cost
        scored.append((-score, context, word))
    return preferred | {c: w for _, c, w in sorted(scored)}
