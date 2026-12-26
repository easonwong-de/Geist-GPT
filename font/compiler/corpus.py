import bz2
import json
import re
from collections import Counter, defaultdict
from hashlib import sha256
from urllib.request import urlopen

from compiler.font import ROOT, fallback_tail

URL = "https://downloads.tatoeba.org/exports/per_language/eng/eng_sentences_CC0.tsv.bz2"
CACHE = ROOT / ".cache/eng.tsv.bz2"
DIALOGUE = ROOT / ".cache/woz-dialogs.json"
DIALOGUE_URL = (
    "https://raw.githubusercontent.com/google-research-datasets/Taskmaster/"
    "d92cb6af3005f1dc09c39e75e7daf4a04905e00b/TM-1-2019/woz-dialogs.json"
)
DIALOGUE_SHA256 = "cd3bc4e968487315d412c044d30af2bf0a4b33c3ef8b74c589f1e1fa832bf72f"
PHRASES = ROOT / "source/phrases.txt"
WORD = r"[a-z]+(?:'[a-z]+)*"
RUN = re.compile(rf"(?<![\w\x27]){WORD}(?: {WORD})*(?![\w\x27])", re.I | re.ASCII)


def phrases(path=PHRASES):
    rules = {}
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        entry = " ".join(line.lower().replace("’", "'").split())
        if not entry:
            continue
        context, _, word = entry.rpartition(" ")
        if len(word) > 16 or not re.fullmatch(rf"(?:{WORD} ){{1,8}}{WORD}", entry):
            raise ValueError(f"{path}:{number}: invalid phrase {entry!r}")
        if context + " " in rules:
            raise ValueError(f"{path}:{number}: duplicate context {context!r}")
        rules[context + " "] = word
    return rules


def dialogue_turns(dialogues):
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


def taskmaster():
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


def sentences_from(path, files):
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


def split(path, files=()):
    sentences = {}
    for line in sentences_from(path, files):
        text = " ".join(line.replace("’", "'").split())
        key = text.lower().rstrip(".!?")
        if key:
            sentences.setdefault(key, text)
    train, test = [], []
    for key, text in sentences.items():
        bucket = sha256(key.encode()).digest()[0] % 10
        (test if bucket == 0 else train).append(text)
    return train, test


def word_prefixes(options):
    """Include completed words in the vote after the first letter."""
    prefixes = defaultdict(Counter)
    for word, hits in options.items():
        for i in range(1, len(word)):
            prefixes[word[:i]][word[i:]] += hits
    for prefix, tails in prefixes.items():
        if len(prefix) > 1:
            tails[""] = options[prefix]
        yield prefix, tails


def mine(
    sentences, min_context_words, max_context_words, min_frequency, min_confidence
):
    if not 0 <= min_context_words <= max_context_words <= 8:
        raise ValueError("Choose a context length between 0 and 8 words")
    if min_frequency < 1 or not 0 <= min_confidence <= 1:
        raise ValueError("Invalid frequency or confidence")
    counts = defaultdict(Counter)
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
    candidates = []

    def consider(context, options):
        word, hits = options.most_common(1)[0]
        if not word and context.endswith(" ") and len(options) > 1:
            word, hits = options.most_common(2)[1]
        confidence = hits / options.total()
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


def completion_frequencies(sentences, rules):
    entries = set()
    for prefix, tail in rules.items():
        entry = prefix + tail
        entries.add(entry)
        if prefix.endswith(" "):
            entries.update(entry[:i] for i, char in enumerate(entry) if char == " ")
    lengths = sorted({entry.count(" ") + 1 for entry in entries})
    frequencies = Counter()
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


def ranked(candidates, preferred=None):
    preferred = preferred or {}
    predictions = {context: word for context, word, *_ in candidates}
    predictions.update(preferred)
    scored = []
    for context, word, hits, confidence in candidates:
        if context in preferred:
            continue
        if (
            context.endswith(" ")
            and fallback_tail(context, predictions) == word
            and not fallback_tail(context[:-1], predictions)
        ):
            continue
        cost = len(context) * 4 + 56
        if context.endswith(" "):
            cost *= len(word) + 1
        score = hits * confidence * len(word) / cost
        scored.append((-score, context, word))
    return preferred | {c: w for _, c, w in sorted(scored)}
