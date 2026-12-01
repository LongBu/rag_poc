"""Offline packaging gate: approved public snapshots and optional real receipt."""
import hashlib
import json
from pathlib import Path
import sys


def check(root):
    sys.path.insert(0, str(root))
    from bedrock_chat.corpus import INDEX_FORMAT, LICENSE_HASHES, approved_corpus, chunks, secret_findings
    documents, fingerprint = approved_corpus(root)
    for name, expected in LICENSE_HASHES.items():
        assert hashlib.sha256((root / 'documents/licenses' / name).read_bytes()).hexdigest() == expected
    assert (root / 'documents/licenses/ThirdPartyNotices.md').is_file()
    allowed = {'manifest.json', 'receipt.json', 'licenses/LICENSE', 'licenses/LICENSE-CODE',
               'licenses/ThirdPartyNotices.md'}
    allowed.update(entry['snapshot'] for entry, _ in documents)
    # The checkout also contains private-use evaluation fixtures, excluded from the image.
    if (root / 'bedrock_chat').is_dir():
        assert {str(path.relative_to(root / 'documents')) for path in (root / 'documents').rglob('*')
                if path.is_file()} <= allowed, 'Unapproved file in packaged corpus'
    receipt = root / 'documents/receipt.json'
    if receipt.exists():
        raw = receipt.read_text(encoding='utf-8')
        data = json.loads(raw)
        assert set(data) == {'format', 'endpoint', 'index', 'corpus_hash', 'model_hash', 'chunks'}
        assert not secret_findings(raw) and data['format'] == INDEX_FORMAT
        assert data['corpus_hash'] == fingerprint and data['chunks'] == len(chunks(documents))
        import re
        assert re.fullmatch(r'https://[a-z0-9-]+\.search\.windows\.net', data['endpoint'])
        assert re.fullmatch(r'corpus-[a-f0-9]{16}-[0-9]{10}', data['index'])
        assert re.fullmatch(r'[a-f0-9]{64}', data['model_hash'])
    print(f'Approved {len(documents)} public snapshots; receipt present: {receipt.exists()} (no cloud calls)')


if __name__ == '__main__':
    check(Path(sys.argv[1]).resolve())
