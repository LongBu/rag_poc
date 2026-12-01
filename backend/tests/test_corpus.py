import json
from pathlib import Path
from unittest.mock import Mock

import pytest

from bedrock_chat import corpus

ROOT = Path(__file__).resolve().parents[2]


def project(tmp_path):
    (tmp_path / 'documents').mkdir()
    (tmp_path / 'documents/manifest.json').write_bytes((ROOT / 'documents/manifest.json').read_bytes())
    return tmp_path


def test_reviewed_manifest():
    data = corpus.manifest(ROOT)
    assert len(data['documents']) == 15
    assert sum(e['kind'] == 'application' for e in data['documents']) == 9
    assert all(e['indexed'] and e['review']['manual'] is True for e in data['documents'])


@pytest.mark.parametrize('change', ['count', 'source', 'duplicate', 'path', 'kind', 'title', 'indexed'])
def test_bad_manifest(tmp_path, change):
    root = project(tmp_path)
    path = root / 'documents/manifest.json'
    data = json.loads(path.read_text())
    if change == 'count':
        data['documents'] = []
    elif change == 'source':
        data['documents'][0]['source'] = '.aws/credentials'
    else:
        key, value = {'duplicate': ('id', data['documents'][1]['id']), 'path': ('snapshot', '../private.md'),
                      'kind': ('kind', 'private'), 'title': ('title', ''), 'indexed': ('indexed', 'yes')}[change]
        data['documents'][0][key] = value
    path.write_text(json.dumps(data))
    with pytest.raises(corpus.CorpusError):
        corpus.manifest(root)


@pytest.mark.parametrize('relative', ['../secret', '/private/secret'])
def test_path_escape(tmp_path, relative):
    with pytest.raises(corpus.CorpusError):
        corpus.safe_path(tmp_path, relative)


def test_symlink(tmp_path):
    (tmp_path / 'link').symlink_to(tmp_path / 'other')
    with pytest.raises(corpus.CorpusError):
        corpus.safe_path(tmp_path, 'link/file.md')


def test_download_and_licenses(monkeypatch):
    import hashlib
    body=b'# Historical article\n\nEvidence'
    notice=b'Explicit license notice'
    monkeypatch.setattr(corpus,'LICENSE_HASHES',{'LICENSE':hashlib.sha256(notice).hexdigest()})
    def read(url):
        if url.endswith('/LICENSE'):return notice
        if url.endswith('/includes/deprecation.md'):return b'Historical SDK notice'
        return body
    monkeypatch.setattr(corpus,'read_remote',read)
    assert corpus.download(corpus.DOWNLOAD_URLS[0])==(body.decode(),corpus.DOWNLOAD_URLS[0])
    body=b'# Embeddings\n[!INCLUDE [Deprecation](../includes/deprecation.md)]'
    assert 'Historical SDK notice' in corpus.download(corpus.DOWNLOAD_URLS[3])[0]
    with pytest.raises(corpus.CorpusError):corpus.download(corpus.LEARN_URLS[0])
    monkeypatch.setattr(corpus,'LICENSE_HASHES',{'LICENSE':'bad'})
    with pytest.raises(corpus.CorpusError):corpus.download(corpus.DOWNLOAD_URLS[0])


@pytest.mark.parametrize('status,body,final',[(500,b'error',None),(200,b'x'*(corpus.MAX_DOWNLOAD+1),None),(200,b'valid','https://evil.example/'),(200,b'\xff',None),(200,b'valid',None)])
def test_remote_boundary(monkeypatch,status,body,final):
    response=Mock(status=status)
    response.read.return_value=body
    response.geturl.return_value=final or corpus.DOWNLOAD_URLS[0]
    response.__enter__=Mock(return_value=response);response.__exit__=Mock(return_value=False)
    monkeypatch.setattr(corpus,'build_opener',lambda *_:Mock(open=Mock(return_value=response)))
    if body==b'valid' and final is None:
        assert corpus.read_remote(corpus.DOWNLOAD_URLS[0])==body
    else:
        with pytest.raises((corpus.CorpusError,UnicodeError)):corpus.read_remote(corpus.DOWNLOAD_URLS[0])
    with pytest.raises(corpus.CorpusError):corpus.read_remote('https://evil.example/')


def test_redirect_boundary():
    from urllib.request import Request
    with pytest.raises(corpus.CorpusError):corpus.LicensedRedirects().redirect_request(None,None,302,'',{},'https://evil.example/')
    assert corpus.LicensedRedirects().redirect_request(Request(corpus.DOWNLOAD_URLS[0]),None,302,'',{},corpus.DOWNLOAD_URLS[1]).full_url==corpus.DOWNLOAD_URLS[1]


def test_candidate_preserves_accepted_snapshot(tmp_path):
    root=project(tmp_path)
    target=root/'documents/microsoft-learn/rag-overview.txt';target.parent.mkdir();target.write_text('accepted')
    fetch=Mock(return_value=('New evidence',corpus.DOWNLOAD_URLS[0]))
    assert corpus.prepare(root,'rag-overview',fetch)=='review required'
    assert target.read_text()=='accepted'
    candidate=root/'backend/artifacts/corpus-candidates/microsoft-learn/rag-overview.txt'
    metadata=json.loads(candidate.with_suffix('.txt.json').read_text())
    assert metadata['review'] is None and metadata['git_revision']==corpus.LICENSED_REVISION
    target.write_text('New evidence')
    assert corpus.prepare(root,'rag-overview',fetch)=='unchanged'
    manifest=root/'documents/manifest.json';data=json.loads(manifest.read_text());data['documents'][9]['download_url']='https://evil.example/';manifest.write_text(json.dumps(data))
    with pytest.raises(corpus.CorpusError):corpus.prepare(root,'rag-overview',fetch)


@pytest.mark.parametrize('text',['','[!INCLUDE [x](x.md)]','<html>error</html>','x'*(1024*1024+1)])
def test_invalid_candidate(tmp_path,text):
    root=project(tmp_path)
    with pytest.raises(corpus.CorpusError):corpus.prepare(root,'rag-overview',lambda _:(text,corpus.DOWNLOAD_URLS[0]))
    assert not (root/'backend/artifacts').exists()


def test_local_exports_and_cli(tmp_path,monkeypatch,capsys):
    root=project(tmp_path)
    source=root/'infra/azure/app/main.tf';source.parent.mkdir(parents=True);source.write_text('resource "example" "test" {}')
    monkeypatch.setattr(corpus.subprocess,'check_output',lambda *a,**k:'revision\n')
    assert corpus.prepare(root,'app-infrastructure')=='review required'
    assert '```hcl' in (root/'backend/artifacts/corpus-candidates/application/app-infrastructure.md').read_text()
    (root/'README.md').write_text('# Public overview')
    monkeypatch.setattr('sys.argv',['prepare','app-readme','--root',str(root)])
    assert corpus.main()==0 and 'review required' in capsys.readouterr().out
    monkeypatch.setattr('sys.argv',['prepare','unknown','--root',str(root)])
    assert corpus.main()==1 and 'Accepted snapshots unchanged' in capsys.readouterr().out
    (root/'README.md').write_bytes(b'x'*(corpus.MAX_DOWNLOAD+1))
    with pytest.raises(corpus.CorpusError):corpus.prepare(root,'app-readme')


def test_failed_fetch_and_module_entry(tmp_path,monkeypatch):
    import runpy
    root=project(tmp_path)
    with pytest.raises(TimeoutError):corpus.prepare(root,'rag-overview',Mock(side_effect=TimeoutError('private')))
    monkeypatch.setattr('sys.argv',['prepare','unknown','--root',str(root)])
    with pytest.raises(SystemExit) as error:runpy.run_module('bedrock_chat.corpus',run_name='__main__')
    assert error.value.code==1


def approved_project(tmp_path):
    import hashlib
    root = project(tmp_path)
    path = root / 'documents/manifest.json'
    data = json.loads(path.read_text())
    data['documents'] = data['documents'][:1]
    entry = data['documents'][0]
    body = '# Public overview\n\nReviewed evidence.\n'
    target = root / 'documents' / entry['snapshot']
    target.parent.mkdir(parents=True)
    target.write_text(body)
    entry.update(sha256=hashlib.sha256(body.encode()).hexdigest(), retrieved_at='2026-11-17')
    entry['review'] = dict(manual=True, secret_check=True, sha256=entry['sha256'], metadata_sha256=corpus.metadata_hash(entry))
    path.write_text(json.dumps(data))
    return root, path, data, target


def test_approval_and_chunking(tmp_path):
    root, path, data, target = approved_project(tmp_path)
    documents, fingerprint = corpus.approved_corpus(root)
    assert len(fingerprint) == 64 and len(documents) == 1
    result = corpus.chunks(documents)
    assert result == corpus.chunks(documents)
    assert result[0]['url'] == '/sources/app-readme'
    assert result[0]['location'] == 'Public overview'
    entry = {**documents[0][0], 'kind': 'microsoft-learn', 'source': corpus.LEARN_URLS[0]}
    pieces = corpus.chunks([(entry, 'Intro\n\n# Section\n\n' + 'x' * 4500 + '\n\nEnd')], version=1)
    assert all(len(p['content']) <= 2000 for p in pieces)
    assert pieces[-1]['url'] == corpus.LEARN_URLS[0]
    assert pieces[1]['location'] == 'Section'
    assert pieces[2]['content'][-200:] == pieces[3]['content'][:200]
    with pytest.raises(corpus.CorpusError):
        corpus.chunks(documents, limit=0)
    with pytest.raises(corpus.CorpusError):
        corpus.chunks([])
    assert corpus.chunks([(entry, '   \n\nEvidence')])[0]['content'].strip() == 'Evidence'


@pytest.mark.parametrize('change', ['body','metadata','review','manual','scan','empty','secret','staged','size'])
def test_unapproved_corpus(tmp_path, change):
    import hashlib
    root, path, data, target = approved_project(tmp_path)
    entry = data['documents'][0]
    if change == 'body':target.write_text('changed')
    elif change == 'metadata':entry['title'] = 'Changed title'
    elif change == 'review':entry['review'] = None
    elif change == 'manual':entry['review']['manual'] = False
    elif change == 'scan':entry['review']['secret_check'] = False
    elif change == 'empty':target.write_text('')
    elif change == 'staged':entry['indexed'] = False
    elif change == 'size':target.write_bytes(b'x' * (1024 * 1024 + 1))
    else:
        target.write_text('ghp_' + 'x' * 30)
        entry['sha256'] = hashlib.sha256(target.read_bytes()).hexdigest()
        entry['review'].update(sha256=entry['sha256'], metadata_sha256=corpus.metadata_hash(entry))
    path.write_text(json.dumps(data))
    with pytest.raises(corpus.CorpusError):corpus.approved_corpus(root)


@pytest.mark.parametrize('text,category', [('-----BEGIN PRIVATE KEY-----','private-key'),
 ('github_pat_'+'x'*30,'github-token'),('eyJabc.defghi.jklmno','bearer-token'),
 ('password='+'x'*30,'secret-assignment'),('12345678-1234-1234-1234-123456789abc','account-identifier'),
 ('/Users/example/private','private-home-path')])
def test_secret_findings(text, category):
    assert category in corpus.secret_findings(text)
    assert text not in corpus.secret_findings(text)
    assert not corpus.secret_findings('00000000-0000-0000-0000-000000000001')

@pytest.mark.parametrize('text', ['', ' ' * 4000])
def test_empty_chunks(text):
    with pytest.raises(corpus.CorpusError):
        corpus.chunks([({'id':'empty','title':'Empty','kind':'application'},text)])


def test_chunks_exclude_bare_headings():
 entry=dict(id='sample',title='Sample',kind='application')
 text='# Parent\n\n## Child\n\n'+'word '*600
 result=corpus.chunks([(entry,text)])
 assert result==corpus.chunks([(entry,text)])
 assert all(len(r['content'])<=2000 and r['location']=='Child' for r in result)
 assert all('word' in r['content'] for r in result)
 assert result[0]['content'][-200:]==result[1]['content'][:200]
 assert len(corpus.chunks([(entry,'# Heading')],version=1))==1
 with pytest.raises(corpus.CorpusError):corpus.chunks([(entry,'# Heading')])
 with pytest.raises(corpus.CorpusError):corpus.chunks([(entry,'Evidence')],version=0)
