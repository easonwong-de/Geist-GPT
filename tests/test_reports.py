import sys

import pytest

import benchmark
import build


def test_terminal_reports(tmp_path, monkeypatch, capsys):
    def split(path, *, files):
        return [], ['You are absolutely right.']

    for module in (build, benchmark):
        monkeypatch.setattr(module, 'OUTPUT', tmp_path)
        monkeypatch.setattr(module, 'split', split)
    monkeypatch.setattr(sys, 'argv', ['build.py', '--version', '2.1.3'])
    build.main()
    assert capsys.readouterr().out == ''

    path = tmp_path / 'GeistGPT-Regular.ttf'
    data = path.read_bytes()
    monkeypatch.setattr(sys, 'argv', ['benchmark.py'])
    benchmark.main()
    output = capsys.readouterr().out
    rows = output.splitlines()
    assert rows[:2] == ['| Metric | Value |', '| --- | ---: |']
    assert len(rows) == 8
    assert all(row.startswith('| ') and row.endswith(' |') and row.count('|') == 3 for row in rows)
    assert rows[2] == f'| Font size | {len(data) / 1024:,.1f} KiB |'
    assert rows[3].startswith('| GSUB size | ')
    assert rows[4].startswith('| Precision | ')
    assert rows[5].startswith('| Coverage | ')
    assert rows[6].startswith('| Median shaping time (256 characters) | ')
    assert rows[7] == '| Evaluation samples | 1 |'
    assert path.read_bytes() == data


def test_missing_font(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(benchmark, 'OUTPUT', tmp_path)
    monkeypatch.setattr(sys, 'argv', ['benchmark.py'])
    with pytest.raises(SystemExit) as error:
        benchmark.main()
    assert error.value.code == 2
    assert 'Run python build.py first' in capsys.readouterr().err
