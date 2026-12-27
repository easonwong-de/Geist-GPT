from collections.abc import Iterable
from itertools import batched
from string import ascii_lowercase, ascii_uppercase
from unicodedata import category

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.otlLib.builder import (
    buildCoverage,
    buildLookup,
    buildSingleSubstSubtable,
)
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables import otTables as ot

type Groups = dict[str, list[str]]
type Row = tuple[list[str], int]


def mark_initials(font: TTFont, groups: Groups) -> None:
    """Mark word initials so rules cannot start inside a word."""
    letters = [g for c in ascii_lowercase for g in groups[c]]
    cmap = font.getBestCmap()
    assert cmap is not None
    word = sorted(
        {
            glyph
            for code, glyph in cmap.items()
            if category(chr(code))[0] in "LMN" or chr(code) in "'’_"
        }
    )
    marked = ["initial." + g for g in letters]
    for name in marked:
        font["glyf"][name] = TTGlyphPen(None).glyph()
        font["hmtx"][name] = 0, 0
    addOpenTypeFeaturesFromString(
        font,
        f"""
        languagesystem DFLT dflt;
        languagesystem latn dflt;
        @letter = [{" ".join(letters)}];
        @initial = [{" ".join(marked)}];
        @word = [@initial .notdef {" ".join(word)}];
        feature calt {{
            lookup MarkInitial {{
                ignore sub @word @letter';
                sub @letter' by @initial;
            }} MarkInitial;
            lookup Restore {{
                sub @initial by @letter;
            }} Restore;
        }} calt;
    """,
        tables=["GSUB"],
    )


def tokens(prefix: str) -> list[str]:
    """Encode word initials as uppercase tokens."""
    return [
        c.upper() if i == 0 or prefix[i - 1] == " " else c for i, c in enumerate(prefix)
    ]


def lookup_record(index: int) -> ot.SubstLookupRecord:
    """Apply a lookup to the first input glyph."""
    record = ot.SubstLookupRecord()
    record.SequenceIndex = 0
    record.LookupListIndex = index
    return record


def rule(
    backtrack: list[int], lookup: int | None = None, lookahead: tuple[int, ...] = ()
) -> ot.ChainSubClassRule:
    """Build a contextual substitution or a guard that blocks one."""
    item = ot.ChainSubClassRule()
    item.Backtrack = backtrack
    item.Input = []
    item.LookAhead = list(lookahead)
    item.SubstLookupRecord = [] if lookup is None else [lookup_record(lookup)]
    return item


def table(
    rows: Iterable[Row],
    classes: ot.ClassDef,
    groups: Groups,
    codes: dict[str, int],
    glyph_map: dict[str, int],
    before_space: bool,
) -> ot.ChainContextSubst:
    """Group contextual rules by their final glyph class."""
    sub = ot.ChainContextSubst()
    sub.Format = 2
    sub.InputClassDef = sub.BacktrackClassDef = classes
    sub.LookAheadClassDef = ot.ClassDef()
    sub.LookAheadClassDef.classDefs = {"linebreak": 2}
    lookahead: tuple[int, ...]
    if before_space:
        sub.LookAheadClassDef.classDefs.update(dict.fromkeys(groups[" "], 1))
        guards = [(0,), (1, 0), (1, 1)]
        lookahead = (1,)
    else:
        guards = [(0,)]
        lookahead = ()
    sub.ChainSubClassSet = [None] * (len(groups) + 1)
    covered = []
    for pattern, lookup in rows:
        index = codes[pattern[-1]]
        rules = sub.ChainSubClassSet[index]
        if rules is None:
            covered.extend(groups[pattern[-1]])
            rules = ot.ChainSubClassSet()
            rules.ChainSubClassRule = [rule([], lookahead=guard) for guard in guards]
            sub.ChainSubClassSet[index] = rules
        backtrack = [codes[c] for c in reversed(pattern[:-1])]
        rules.ChainSubClassRule.append(rule(backtrack, lookup, lookahead))
    sub.Coverage = buildCoverage(covered, glyph_map)
    return sub


def preview_name(tail: str) -> str:
    """Encode a completion as a glyph name."""
    return "preview." + tail.replace(" ", "_")


def capitalise_previews(
    lookups: list[ot.Lookup],
    mapping: dict[str, str],
    groups: Groups,
    glyph_map: dict[str, int],
) -> None:
    """Select uppercase previews after capitalised letter sequences."""
    action = len(lookups)
    lookups.append(buildLookup([buildSingleSubstSubtable(mapping)], table="GSUB"))
    capitals = buildCoverage(ascii_uppercase, glyph_map)
    spaces = buildCoverage(groups[" "], glyph_map)
    quotes = buildCoverage(groups["'"], glyph_map)
    previews = buildCoverage(mapping, glyph_map)
    tables = []
    for backtrack in (
        [capitals, capitals],
        [capitals, spaces, capitals, capitals],
        [quotes, capitals, capitals],
        [capitals, quotes, capitals],
    ):
        sub = ot.ChainContextSubst()
        sub.Format = 3
        sub.BacktrackCoverage = backtrack
        sub.InputCoverage = [previews]
        sub.LookAheadCoverage = []
        sub.SubstLookupRecord = [lookup_record(action)]
        tables.append(sub)
    lookups.append(buildLookup(tables, table="GSUB", extension=True))


def substitute(font: TTFont, states: dict[str, str], capitals: dict[str, str]) -> None:
    """Install contextual alternates in longest-prefix order."""
    font["glyf"]["linebreak"] = TTGlyphPen(None).glyph()
    font["hmtx"]["linebreak"] = 0, 0
    for subtable in font["cmap"].tables:
        if subtable.isUnicode():
            subtable.cmap.update(dict.fromkeys((10, 13, 0x2028, 0x2029), "linebreak"))
    cmap = font.getBestCmap()
    assert cmap is not None
    groups = {c: [c, c.upper()] for c in ascii_lowercase}
    mark_initials(font, groups)
    for c in ascii_lowercase:
        groups[c.upper()] = ["initial." + g for g in groups[c]]
    groups[" "] = sorted({cmap[32], cmap[160]})
    groups["'"] = ["quotesingle", "quoteright"]
    codes = {c: i for i, c in enumerate(groups, 1)}
    classes = ot.ClassDef()
    classes.classDefs = {g: codes[c] for c in groups for g in groups[c]}
    gsub = font["GSUB"].table
    lookups = gsub.LookupList.Lookup
    first_action = len(lookups)
    actions: dict[str, dict[str, int]] = {}
    rows: dict[bool, list[Row]] = {True: [], False: []}
    for prefix, tail in sorted(states.items(), key=lambda pair: -len(pair[0])):
        before_space = prefix.endswith(" ")
        pattern = tokens(prefix.removesuffix(" "))
        last = pattern[-1]
        by_tail = actions.setdefault(last, {})
        if tail not in by_tail:
            index = first_action + len(by_tail)
            if index == len(lookups):
                sub = ot.MultipleSubst()
                sub.mapping = {}
                lookups.append(buildLookup([sub], table="GSUB"))
            by_tail[tail] = index
            mapping = lookups[index].SubTable[0].mapping
            for glyph in groups[last]:
                mapping[glyph] = [glyph, preview_name(tail)]
        index = by_tail[tail]
        rows[before_space].append((pattern, index))
    glyph_map = font.getReverseGlyphMap(rebuild=True)
    tables = [
        table(batch, classes, groups, codes, glyph_map, before_space)
        for before_space in (True, False)
        for batch in batched(rows[before_space], 256)
    ]
    feature = gsub.FeatureList.FeatureRecord[0].Feature
    restore = feature.LookupListIndex[-1]
    feature.LookupListIndex.append(len(lookups))
    lookups.append(lookups[restore])
    lookups[restore] = buildLookup(tables, table="GSUB", extension=True)
    capitalise_previews(lookups, capitals, groups, glyph_map)
    feature.LookupListIndex.append(len(lookups) - 1)
