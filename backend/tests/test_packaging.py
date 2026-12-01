import json
from pathlib import Path
import runpy
import shutil
import pytest

ROOT = Path(__file__).resolve().parents[2]
CHECK = runpy.run_path(str(ROOT / 'backend/scripts/check-corpus.py'))['check']


def test_public_bundle_gate(tmp_path):
    CHECK(ROOT)
    shutil.copytree(ROOT / 'documents', tmp_path / 'documents')
    manifest = json.loads((tmp_path / 'documents/manifest.json').read_text())
    from bedrock_chat.corpus import approved_corpus, chunks
    documents, fingerprint = approved_corpus(tmp_path)
    receipt = dict(format=4, endpoint='https://synthetic.search.windows.net',
                   index='corpus-aaaaaaaaaaaaaaaa-1700000000', corpus_hash=fingerprint,
                   model_hash='b'*64, chunks=len(chunks(documents)))
    path = tmp_path / 'documents/receipt.json'
    path.write_text(json.dumps(receipt))
    CHECK(tmp_path)
    for field, value in [('format', 2), ('endpoint', 'http://unsafe'), ('corpus_hash', 'bad'),
                         ('index', 'unowned'), ('model_hash', 'bad'), ('threshold', float('nan')),
                         ('secret', 'forbidden-extra-field')]:
        path.write_text(json.dumps({**receipt, field: value}))
        with pytest.raises(AssertionError):
            CHECK(tmp_path)
    path.unlink()
    snapshot = tmp_path / 'documents' / manifest['documents'][0]['snapshot']
    snapshot.write_text(snapshot.read_text() + '\nUnreviewed content')
    with pytest.raises(ValueError):
        CHECK(tmp_path)


def test_packaged_extra_file_rejected(tmp_path):
    shutil.copytree(ROOT / 'documents', tmp_path / 'documents')
    (tmp_path / 'bedrock_chat').mkdir()
    with pytest.raises(AssertionError, match='Unapproved file'):
        CHECK(tmp_path)
