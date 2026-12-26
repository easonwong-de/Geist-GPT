import re
from io import BytesIO
from pathlib import Path

import uharfbuzz as hb
from fontTools.colorLib.builder import buildCOLR, buildCPAL
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.subset import Options, Subsetter
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables.otTables import PaintFormat

from compiler.substitution import preview_name, substitute

ROOT = Path(__file__).resolve().parents[1]
FAMILY = "Geist GPT"
POSTSCRIPT_NAME = "GeistGPT-Regular"
PHRASE_CONFIDENCE = 0.65


def serialise(font):
    buf = BytesIO()
    font.save(buf)
    return buf.getvalue()


def font_revision(version):
    if not re.fullmatch(r"(0|[1-9][0-9]{0,4})(?:\.(0|[1-9][0-9]?)){2}", version):
        raise ValueError("Expected MAJOR.MINOR.PATCH with minor and patch in 0–99")
    major, minor, patch = map(int, version.split("."))
    if major > 32767:
        raise ValueError("Major version exceeds 32767")
    return f"{major}.{minor:02d}{patch:02d}"


def base_font(version="0.0.0"):
    revision = font_revision(version)
    font = TTFont(ROOT / "source/Geist-Regular.ttf", recalcTimestamp=False)
    options = Options()
    options.drop_tables.append("meta")
    options.layout_features = ["kern"]
    options.name_IDs = [0, 8, 9, 12, 13, 14]
    options.glyph_names = True
    subset = Subsetter(options=options)
    subset.populate(unicodes=range(32, 127), text="\u00a0‘’“”–—…")
    subset.subset(font)
    if "GSUB" in font:
        del font["GSUB"]
    names = {
        0: (ROOT / "source/OFL.txt").read_text().split("\n\n", 1)[0],
        1: FAMILY,
        2: "Regular",
        3: f"{version};{POSTSCRIPT_NAME}",
        4: FAMILY + " Regular",
        5: f"Version {revision}; {version}",
        6: POSTSCRIPT_NAME,
        10: "Geist GPT is a font that suggests what comes next as you type.",
        11: "https://github.com/easonwong-de/Geist-GPT",
        16: FAMILY,
        17: "Regular",
        19: "you are absolutely",
    }
    for key, value in names.items():
        font["name"].setName(value, key, 3, 1, 0x409)
    font["head"].fontRevision = float(revision)
    return serialise(font)


def add_previews(font, base, tails, opacity):
    """Keep the two case variants in matching, contiguous glyph ranges."""
    face = hb.Font(hb.Face(base))
    glyf = font["glyf"]
    metrics = font["hmtx"].metrics
    layers = {}
    capitals = {preview_name(tail): preview_name(tail.upper()) for tail in tails}
    for tail in tails + [tail.upper() for tail in tails]:
        name = preview_name(tail)
        buf = hb.Buffer()
        buf.add_str(tail)
        buf.guess_segment_properties()
        hb.shape(face, buf)
        pen = TTGlyphPen(glyf)
        x = 0
        for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
            glyph = font.getGlyphName(info.codepoint)
            if glyf[glyph].numberOfContours:
                pen.addComponent(glyph, (1, 0, 0, 1, x + pos.x_offset, pos.y_offset))
            x += pos.x_advance
        outline = name + ".ink"
        glyf[outline] = pen.glyph()
        glyf[outline].recalcBounds(glyf)
        metrics[outline] = x, glyf[outline].xMin
        paint = {
            "Format": PaintFormat.PaintGlyph,
            "Glyph": outline,
            "Paint": {
                "Format": PaintFormat.PaintSolid,
                "PaletteIndex": 0xFFFF,
                "Alpha": opacity,
            },
        }
        layers[name] = paint
    for name in layers:
        glyf[name] = TTGlyphPen(None).glyph()
        metrics[name] = 0, 0
    font["COLR"] = buildCOLR(layers, version=1)
    font["CPAL"] = buildCPAL([[(0.5, 0.5, 0.5, 1)]])
    return capitals


def web_font(data):
    """Use COLR v0 for WebKit and retain preview bounds for Firefox."""
    font = TTFont(BytesIO(data), recalcTimestamp=False)
    if "COLR" in font:
        layers = {}
        for record in font["COLR"].table.BaseGlyphList.BaseGlyphPaintRecord:
            glyph = record.BaseGlyph
            outline = record.Paint.Glyph
            font["glyf"][glyph] = font["glyf"][outline]
            font["hmtx"][glyph] = 0, font["hmtx"][outline][1]
            layers[glyph] = [(outline, 0)]
        font["COLR"] = buildCOLR(layers, version=0)
    font.flavor = "woff2"
    return serialise(font)


def fallback_tail(prefix, predictions):
    while " " in prefix:
        prefix = prefix.partition(" ")[2]
        if prefix in predictions:
            return predictions[prefix]


def expand(rules, frequencies=None):
    """Choose the most frequent next word, extending reliable phrases."""
    frequencies = frequencies or {}
    states = {}
    scores = {}
    for context, word in rules.items():
        text = context + word
        hits = frequencies.get(text, 0)
        positions = range(1, len(text)) if context.endswith(" ") else (len(context),)
        for i in positions:
            prefix = text[:i]
            start = i - 1 if prefix.endswith(" ") else i
            end = text.find(" ", i + 1)
            first = hits if end == -1 else frequencies.get(text[:end], 0)
            boundary = 0
            if text[i] == " " and len(prefix.rpartition(" ")[2]) > 1:
                boundary = frequencies.get(prefix, 0)
            extend = end != -1 and hits >= PHRASE_CONFIDENCE * first
            score = max(boundary, first), first, extend and hits > 0, hits
            if prefix in scores and score <= scores[prefix]:
                continue
            scores[prefix] = score
            if end != -1 and not extend:
                states[prefix] = text[start:end]
            else:
                states[prefix] = text[start:]
    return {
        prefix: tail
        for prefix, tail in states.items()
        if fallback_tail(prefix, states) != tail
    }


def compile_font(base, rules, opacity=0.5, frequencies=None):
    font = TTFont(BytesIO(base), recalcTimestamp=False)
    if not rules:
        return base
    states = expand(rules, frequencies)
    capitals = add_previews(font, base, sorted(set(states.values())), opacity)
    substitute(font, states, capitals)
    return serialise(font)
