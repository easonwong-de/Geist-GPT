import re
from io import BytesIO
from pathlib import Path

import uharfbuzz as hb
from fontTools.colorLib.builder import buildCOLR, buildCPAL
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.subset import Options, Subsetter
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables.otTables import PaintFormat

from compiler.substitution import substitute

ROOT = Path(__file__).resolve().parents[1]
FAMILY = "Geist GPT"
POSTSCRIPT_NAME = "GeistGPT-Regular"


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


def base_font(version="1.0.0"):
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
    face = hb.Font(hb.Face(base))
    glyf = font["glyf"]
    metrics = font["hmtx"].metrics
    layers = {}
    for tail in sorted(tails):
        name = "preview." + tail.replace(" ", "_")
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
        glyf[name] = TTGlyphPen(None).glyph()
        metrics[name] = 0, 0
    font["COLR"] = buildCOLR(layers, version=1)
    font["CPAL"] = buildCPAL([[(0.5, 0.5, 0.5, 1)]])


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


def expand(rules, frequencies=None):
    frequencies = frequencies or {}
    entries = [context + " " + word for context, word in rules.items()]
    entries.sort(key=lambda text: frequencies.get(text, 0), reverse=True)
    states = {}
    for text in entries:
        for i in range(1, len(text)):
            prefix = text[:i]
            start = i - 1 if prefix.endswith(" ") else i
            states.setdefault(prefix, text[start:])
    return states


def compile_font(base, rules, opacity=0.5, frequencies=None):
    font = TTFont(BytesIO(base), recalcTimestamp=False)
    if not rules:
        return base
    states = expand(rules, frequencies)
    add_previews(font, base, set(states.values()), opacity)
    substitute(font, states)
    return serialise(font)
