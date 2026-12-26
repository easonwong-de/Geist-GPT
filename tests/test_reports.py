import sys

import pytest
from fontTools.ttLib import TTFont

import benchmark
import build


def test_terminal_reports(tmp_path, monkeypatch, capsys):
    def split(path, *, files):
        return [], ['You are absolutely right.']

    for module in (build, benchmark):
        monkeypatch.setattr(module, 'OUTPUT', tmp_path)
        monkeypatch.setattr(module, 'split', split)
    public = tmp_path / 'public'
    public.mkdir()
    monkeypatch.setattr(build, 'PUBLIC', public)
    monkeypatch.setattr(sys, 'argv', ['build.py', '--version', '2.1.3'])
    build.main()
    assert capsys.readouterr().out == ''

    path = tmp_path / 'GeistGPT-Regular.ttf'
    woff = path.with_suffix('.woff')
    assert woff.read_bytes() == (public / woff.name).read_bytes()
    assert not (public / path.name).exists()
    licence = (build.ROOT / 'source/OFL.txt').read_text()
    assert (tmp_path / 'OFL.txt').read_text() == (public / 'OFL.txt').read_text() == licence
    with TTFont(path) as desktop, TTFont(woff) as web:
        with TTFont(build.ROOT / 'source/Geist-Regular.ttf') as original:
            for font in (desktop, web):
                names = font['name']
                assert original['name'].getDebugName(0) in names.getDebugName(0)
                assert licence.startswith(names.getDebugName(0))
                for key in (13, 14):
                    assert names.getDebugName(key) == original['name'].getDebugName(key)
        assert web.flavor == 'woff'
        assert desktop['COLR'].version == 1
        assert web['COLR'].version == 0
        assert web['head'].fontRevision == desktop['head'].fontRevision
        assert web.getTableData('GSUB') == desktop.getTableData('GSUB')
    data = path.read_bytes()
    monkeypatch.setattr(sys, 'argv', ['benchmark.py'])
    benchmark.main()
    output = capsys.readouterr().out
    rows = output.splitlines()
    assert rows[:2] == ['| Metric | Value |', '| --- | ---: |']
    assert len(rows) == 10
    assert all(row.startswith('| ') and row.endswith(' |') and row.count('|') == 3 for row in rows[:8])
    assert rows[2].startswith('| GSUB/TTF size | ') and rows[2].endswith(f' / {len(data) / 1024:,.1f} KiB |')
    assert rows[3].startswith('| GSUB/WOFF size | ') and rows[3].endswith(f' / {woff.stat().st_size / 1024:,.1f} KiB |')
    assert rows[4].startswith('| Precision | ')
    assert rows[5].startswith('| Coverage | ')
    assert rows[6].startswith('| Median shaping time | ')
    assert rows[7] == '| Evaluation samples | 1 |'
    assert rows[8] == ''
    assert rows[9] == '[Metric definitions](https://github.com/easonwong-de/Geist-GPT/blob/main/.github/CONTRIBUTING.md#benchmark)'
    assert path.read_bytes() == data


def test_missing_font(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(benchmark, 'OUTPUT', tmp_path)
    monkeypatch.setattr(sys, 'argv', ['benchmark.py'])
    with pytest.raises(SystemExit) as error:
        benchmark.main()
    assert error.value.code == 2
    assert 'Run python build.py first' in capsys.readouterr().err
