"""Keep release documentation usable without the developer's evaluation data."""
import json
import re
from pathlib import Path

from tools.build_release import ROOT, public_files


def test_public_sample_manifest():
    files = {p.relative_to(ROOT).as_posix() for p in public_files()}
    records = json.loads((ROOT / 'example/SAMPLES.json').read_text(encoding='utf-8'))
    samples = {'example/' + row['file'] for row in records if row.get('redistributable') is True}
    assert len(samples) == 4
    assert {p for p in files if p.startswith('example/')} == samples | {
        'example/README.md', 'example/SAMPLES.json'}
    assert {'app.py', 'windows_ocr.ps1', 'semlegend/workspace.py', 'semlegend/theme.py',
            'semlegend/panels.py', 'tests/test_distribution.py'} <= files
    assert not {p for p in files if p.startswith(('example_archive/', 'validation_output/', '.build/'))}


def test_public_document_links():
    files = set(public_files())
    for doc in files:
        assert doc.is_file()
        if doc.suffix != '.md':
            continue
        for href in re.findall(r'\]\(([^)]+)\)', doc.read_text(encoding='utf-8')):
            path = href.split('#', 1)[0]
            if path and '://' not in path:
                target = (doc.parent / Path(path)).resolve()
                assert target in files, (doc, href)
