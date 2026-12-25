import argparse
import shutil
import tomllib
from io import BytesIO

from fontTools.ttLib import TTFont

from compiler.corpus import CACHE, completion_frequencies, mine, phrases, ranked, split
from compiler.font import POSTSCRIPT_NAME, ROOT, base_font, compile_font, web_font

OUTPUT = ROOT / 'dist'
PUBLIC = ROOT / 'playground/public'


def settings():
    return tomllib.loads((ROOT / 'config.toml').read_text())


def sizes(data):
    font = TTFont(BytesIO(data))
    return {tag: entry.length for tag, entry in font.reader.tables.items()}


def fit(base, rules, max_gsub_kib, max_font_kib, **options):
    if max_gsub_kib < 0 or len(base) > max_font_kib * 1024:
        raise ValueError(f'Invalid limits. The base font needs {len(base)} bytes.')
    if not 0 < options.get('opacity', 0.5) <= 1:
        raise ValueError('Opacity must be greater than zero and at most one')
    ordered = list(rules.items())
    best = base
    low, high = 0, len(ordered)
    count = min(high, max(1, int(max_gsub_kib * 5)))
    expanding = True
    while low < high:
        data = compile_font(base, dict(ordered[:count]), **options)
        if len(data) <= max_font_kib * 1024 and sizes(data).get('GSUB', 0) <= max_gsub_kib * 1024:
            best, low = data, count
        else:
            high = count - 1
            expanding = False
        count = min(count * 2, high) if expanding else (low + high + 1) // 2
    return best, dict(ordered[:low])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--version', default='1.0.0', help='Release version, e.g. 1.2.3')
    args = parser.parse_args()
    try:
        base = base_font(args.version)
    except ValueError as error:
        parser.error(str(error))
    config = settings()
    train, _ = split(CACHE, **config['source'])
    preferred = phrases()
    rules = ranked(mine(train, **config['completion']), preferred)
    frequencies = completion_frequencies(train, rules)
    data, _ = fit(base, rules, frequencies=frequencies,
                  **config['budget'], **config['font'])
    OUTPUT.mkdir(exist_ok=True)
    (OUTPUT / f'{POSTSCRIPT_NAME}.ttf').write_bytes(data)
    woff = web_font(data)
    for directory in (OUTPUT, PUBLIC):
        if directory.is_dir():
            (directory / f'{POSTSCRIPT_NAME}.woff').write_bytes(woff)
            for name in ('OFL.txt', 'NOTICE.txt'):
                shutil.copyfile(ROOT / 'source' / name, directory / name)


if __name__ == '__main__':
    main()
