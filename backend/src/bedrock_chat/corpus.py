"""Explicit corpus preparation; never imported by the query or image build path."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, build_opener

APPLICATION_SOURCES = (
    'README.md', 'docs/azure-app.md', 'docs/azure-auth.md', 'docs/azure-web.md',
    'docs/azure-history.md', 'docs/azure-costs.md', 'docs/azure-rag.md',
    'infra/azure/app/main.tf', 'infra/azure/app/identity.tf',
)
LEARN_PATHS = (
    'search/retrieval-augmented-generation-overview', 'search/vector-search-overview',
    'search/hybrid-search-overview', 'foundry/openai/how-to/embeddings',
    'container-apps/managed-identity', 'search/search-how-to-create-search-index',
)
LEARN_URLS = tuple('https://learn.microsoft.com/en-us/azure/' + p for p in LEARN_PATHS)
MAX_DOWNLOAD = 2 * 1024 * 1024


LICENSED_REVISION = 'd3f6cad1dc6eb96ad90d7b407b9147605435952c'
LICENSED_BASE = 'https://raw.githubusercontent.com/MicrosoftDocs/azure-docs/' + LICENSED_REVISION + '/'
LICENSED_PATHS = (
    'articles/search/retrieval-augmented-generation-overview.md',
    'articles/search/vector-search-overview.md',
    'articles/search/hybrid-search-overview.md',
    'articles/ai-services/openai/how-to/embeddings.md',
    'articles/container-apps/managed-identity.md',
    'articles/search/search-how-to-create-search-index.md',
)
DOWNLOAD_URLS = tuple(LICENSED_BASE + path for path in LICENSED_PATHS)
LICENSE_HASHES = {'LICENSE': '15c406491bac79b9344852d0dc85a3345528dbdadf2c812f9468e0629258be90', 'LICENSE-CODE': '91f7258203fd43ba6d6f7f72b644eaedee9e3430f035c053beb6f34052f045e2'}
DEPRECATION_PATH = 'articles/ai-services/openai/includes/deprecation.md'
ALLOWED_DOWNLOADS = set(DOWNLOAD_URLS) | {LICENSED_BASE + name for name in (*LICENSE_HASHES, DEPRECATION_PATH)}


class CorpusError(ValueError):
    """Safe to display; never includes document contents or provider errors."""


def safe_path(root, relative):
    if not isinstance(relative, str) or Path(relative).is_absolute() or '..' in Path(relative).parts:
        raise CorpusError('Invalid corpus path')
    path = root / relative
    if not path.resolve().is_relative_to(root.resolve()) or any(p.is_symlink() for p in (path, *path.parents)):
        raise CorpusError('Corpus paths cannot escape or use symlinks')
    return path


def manifest(root):
    data = json.loads((root / 'documents/manifest.json').read_text(encoding='utf-8'))
    entries = data.get('documents')
    if data.get('version') != 1 or not isinstance(entries, list) or not 1 <= len(entries) <= 20:
        raise CorpusError('Expected a bounded reviewed source list')
    if not {e.get('source') for e in entries} <= set(APPLICATION_SOURCES + LEARN_URLS):
        raise CorpusError('Source list differs from reviewed allowlist')
    ids, paths = set(), set()
    for entry in entries:
        ident = entry.get('id', '')
        target = entry.get('snapshot', '')
        kind = 'application' if entry['source'] in APPLICATION_SOURCES else 'microsoft-learn'
        if (not re.fullmatch(r'[a-z][a-z0-9-]{0,63}', ident) or ident in ids
                or target in paths or entry.get('kind') != kind
                or not target.startswith(kind + '/') or Path(target).suffix not in {'.md', '.txt'}
                or not entry.get('title') or not entry.get('attribution') or type(entry.get('indexed')) is not bool):
            raise CorpusError('Invalid corpus entry')
        safe_path(root / 'documents', target)
        ids.add(ident)
        paths.add(target)
    return data


class LicensedRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if newurl not in ALLOWED_DOWNLOADS:
            raise CorpusError('Download redirect left the pinned source allowlist')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def read_remote(url):
    if url not in ALLOWED_DOWNLOADS:
        raise CorpusError('Download URL is not an approved pinned source')
    with build_opener(LicensedRedirects()).open(url, timeout=30) as response:
        body = response.read(MAX_DOWNLOAD + 1)
        if response.status != 200 or len(body) > MAX_DOWNLOAD or response.geturl() != url:
            raise CorpusError('Download failed, redirected or exceeded size limit')
        body.decode('utf-8', errors='strict')
        return body


def download(url):
    if url not in DOWNLOAD_URLS:
        raise CorpusError('Expected one of the six licensed source URLs')
    for name, expected in LICENSE_HASHES.items():
        if hashlib.sha256(read_remote(LICENSED_BASE + name)).hexdigest() != expected:
            raise CorpusError('Pinned license notice changed')
    text = read_remote(url).decode('utf-8', errors='strict')
    if url.endswith('/how-to/embeddings.md'):
        include = '[!INCLUDE [Deprecation](../includes/deprecation.md)]'
        text = text.replace(include, read_remote(LICENSED_BASE + DEPRECATION_PATH).decode('utf-8', errors='strict'))
    return text, url


def prepare(root, ident, fetch=download):
    data = manifest(root)
    entries = [e for e in data['documents'] if e['id'] == ident]
    if not entries:
        raise CorpusError('Unknown source ID')
    entry = entries[0]
    if entry['kind'] == 'application':
        source = safe_path(root, entry['source'])
        raw = source.read_bytes()
        if len(raw) > MAX_DOWNLOAD:
            raise CorpusError('Source exceeded size limit')
        text = raw.decode('utf-8', errors='strict')
        if source.suffix == '.tf':
            text = '# ' + entry['title'] + '\n\n```hcl\n' + text + '\n```\n'
        final = entry['source']
        revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip()
    else:
        expected_url = DOWNLOAD_URLS[LEARN_URLS.index(entry['source'])]
        if entry.get('download_url') != expected_url:
            raise CorpusError('Manifest download URL differs from pinned source')
        text, final = fetch(expected_url)
        revision = LICENSED_REVISION
    if not text.strip() or re.search(r'\[!INCLUDE\b|<html\b|<!DOCTYPE', text, re.I):
        raise CorpusError('Empty, HTML or unresolved include content')
    body = text.encode('utf-8')
    if len(body) > 1024 * 1024:
        raise CorpusError('Snapshot exceeds document limit')
    digest = hashlib.sha256(body).hexdigest()
    target = safe_path(root / 'documents', entry['snapshot'])
    # Preparation only writes candidates; accepted snapshots and their reviews stay intact.
    candidate = safe_path(root / 'backend/artifacts/corpus-candidates', entry['snapshot'])
    candidate.parent.mkdir(parents=True, exist_ok=True)
    candidate.write_bytes(body)
    metadata = dict(source=entry['source'], final_source=final, sha256=digest,
                    retrieved_at=datetime.now(timezone.utc).isoformat(), git_revision=revision,
                    extraction_version=2, attribution=entry['attribution'], review=None)
    candidate.with_suffix(candidate.suffix + '.json').write_text(json.dumps(metadata, indent=2) + '\n')
    return 'unchanged' if target.exists() and hashlib.sha256(target.read_bytes()).hexdigest() == digest else 'review required'



def metadata_hash(entry):
    return hashlib.sha256(json.dumps({k: v for k, v in entry.items() if k != 'review'},
                                    sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def secret_findings(text):
    patterns = {
        'private-key': r'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----',
        'github-token': r'\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})',
        'bearer-token': r'\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+',
        'secret-assignment': r'(?i)(?:password|api[_-]?key|accountkey|client[_-]?secret|access[_-]?token)\s*[=:]\s*["\']?[A-Za-z0-9+/_.=-]{20,}',
        'account-identifier': r'\b(?!00000000-0000-0000-0000-0000000000[0-9]{2}\b)[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}\b',
        'private-home-path': r'/(?:Users|home)/[A-Za-z0-9_.-]+/',
    }
    return sorted(name for name, pattern in patterns.items() if re.search(pattern, text))


def approved_corpus(root):
    data = manifest(root)
    documents, total = [], 0
    for entry in data['documents']:
        if not entry['indexed']:
            continue
        path = safe_path(root / 'documents', entry['snapshot'])
        body = path.read_bytes()
        total += len(body)
        if len(body) > 1024 * 1024 or total > 10 * 1024 * 1024:
            raise CorpusError('Corpus byte limit exceeded')
        text = body.decode('utf-8', errors='strict')
        digest = hashlib.sha256(body).hexdigest()
        review = entry.get('review')
        if (not text.strip() or not isinstance(review, dict) or review.get('manual') is not True
                or review.get('secret_check') is not True or review.get('sha256') != digest
                or review.get('metadata_sha256') != metadata_hash(entry)
                or not entry.get('retrieved_at') or not entry.get('sha256') == digest):
            raise CorpusError('Corpus approval missing or changed')
        if secret_findings(text + json.dumps(entry, sort_keys=True)):
            raise CorpusError('Unresolved sensitive corpus content')
        documents.append((entry, text))
    if not documents:
        raise CorpusError('No approved indexed documents')
    fingerprint = hashlib.sha256(json.dumps([(e['id'], e['sha256'], metadata_hash(e)) for e, _ in documents],
                                           sort_keys=True).encode()).hexdigest()
    return documents, fingerprint


CHUNK_FORMAT = 3
INDEX_FORMAT = 4


def chunks(documents, limit=1500, *, version=CHUNK_FORMAT):
    if version not in (1, CHUNK_FORMAT):
        raise CorpusError('Unsupported chunk format')
    size = 2000
    result = []
    for entry, text in documents:
        heading, pending = entry['title'], ''
        sections = []
        for paragraph in re.split(r'\n\s*\n', text):
            if entry['kind'] == 'microsoft-learn' and paragraph.startswith((
                    'Source: https://', 'Microsoft Corporation and contributors.')):
                continue
            if re.match(r'^#{1,6} ', paragraph):
                if pending:
                    sections.append((heading, pending))
                    pending = ''
                heading = paragraph.splitlines()[0].lstrip('# ').strip()
            if pending and len(pending) + len(paragraph) + 2 > size:
                sections.append((heading, pending))
                pending = ''
            pending += ('\n\n' if pending else '') + paragraph
        if pending:
            sections.append((heading, pending))
        ordinal = 0
        for location, section in sections:
            for start in range(0, len(section), size - 200):
                content = section[start:start + size]
                if (not content.strip() or version != 1 and all(
                        not part.strip() or re.fullmatch(r'#{1,6} [^\n]+', part.strip())
                        for part in re.split(r'\n\s*\n', content))):
                    continue
                ordinal += 1
                digest = hashlib.sha256(content.encode()).hexdigest()
                result.append(dict(id=f"{entry['id']}-{ordinal}-{digest[:16]}",
                                   document_id=entry['id'], title=entry['title'], content=content,
                                   location=location, kind='chunk',
                                   url=entry['source'] if entry['kind'] == 'microsoft-learn' else '/sources/' + entry['id']))
                if len(result) > limit:
                    raise CorpusError('Corpus chunk limit exceeded')
                if start + size >= len(section):
                    break
    if not result:
        raise CorpusError('No usable chunks')
    return result

def main():
    parser = argparse.ArgumentParser(description='Prepare an unapproved corpus candidate; no embedding or upload')
    parser.add_argument('source_id')
    parser.add_argument('--root', type=Path, default=Path.cwd())
    args = parser.parse_args()
    try:
        print(args.source_id + ': ' + prepare(args.root.resolve(), args.source_id))
        return 0
    except Exception:
        print('Preparation failed; check source ID, path, content and download availability. Accepted snapshots unchanged.')
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
