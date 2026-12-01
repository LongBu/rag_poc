"""Explicit billable ingestion. Never called by application startup or queries."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
import time

from azure.search.documents import SearchClient
from azure.search.documents.indexes import SearchIndexClient
from azure.search.documents.indexes.models import (
    ExhaustiveKnnAlgorithmConfiguration, ExhaustiveKnnParameters, SearchField,
    SearchFieldDataType, SearchIndex, SimpleField, VectorSearch, VectorSearchProfile,
)

from .corpus import INDEX_FORMAT, CorpusError, approved_corpus, chunks
from .embeddings import batches, create_embeddings, embed, embedding_settings
from .search import SOURCE_FIELDS, credential, search_settings, vector
import tiktoken


def atomic_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w', dir=path.parent, delete=False, encoding='utf-8') as handle:
        json.dump(data, handle, ensure_ascii=False, sort_keys=True)
        handle.write('\n')
        temporary = handle.name
    os.replace(temporary, path)


def schema(name):
    fields = [SimpleField(name='id', type=SearchFieldDataType.String, key=True)]
    fields += [SearchField(name=field, type=SearchFieldDataType.String,
                           filterable=field in {'kind', 'corpus_hash', 'model_hash'},
                           searchable=field in {'title', 'content', 'location'}) for field in SOURCE_FIELDS if field != 'id']
    fields.append(SearchField(name='embedding', type=SearchFieldDataType.Collection(SearchFieldDataType.Single),
                              searchable=True, vector_search_dimensions=1536,
                              vector_search_profile_name='exhaustive-cosine'))
    return SearchIndex(name=name, fields=fields, vector_search=VectorSearch(
        algorithms=[ExhaustiveKnnAlgorithmConfiguration(name='cosine', parameters=ExhaustiveKnnParameters(metric='cosine'))],
        profiles=[VectorSearchProfile(name='exhaustive-cosine', algorithm_configuration_name='cosine')]))


def vectors_for(client, settings, rows, artifact, tokenizer):
    _, _, fingerprint = embedding_settings(settings)
    cache = {}
    if artifact.exists():
        lines = artifact.read_text(encoding='utf-8').splitlines()
        header = json.loads(lines[0])
        if header == {'format': 1, 'model_hash': fingerprint}:
            for line in lines[1:]:
                item = json.loads(line)
                if item['id'] in cache:
                    raise CorpusError('Duplicate artifact vector')
                cache[item['id']] = vector(item['vector'])
    batches([row['content'] for row in rows], tokenizer)
    missing = [row for row in rows if row['id'] not in cache]
    usage = 0
    if missing:
        values, usage = embed(client, settings, [row['content'] for row in missing], tokenizer)
        cache.update(zip((row['id'] for row in missing), values, strict=True))
    artifact.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w', dir=artifact.parent, delete=False, encoding='utf-8') as handle:
        handle.write(json.dumps({'format': 1, 'model_hash': fingerprint}) + '\n')
        for row in rows:
            handle.write(json.dumps({'id': row['id'], 'vector': cache[row['id']]}) + '\n')
        temporary = handle.name
    os.replace(temporary, artifact)
    return [dict(row, embedding=cache[row['id']]) for row in rows], usage


def schema_matches(actual, expected):
    # Search returns extra default properties; compare every explicitly requested value.
    if isinstance(expected, dict):
        return isinstance(actual, dict) and all(key in actual and schema_matches(actual[key], value)
                                                for key, value in expected.items())
    if isinstance(expected, list):
        return (isinstance(actual, list) and len(actual) == len(expected)
                and all(schema_matches(a, e) for a, e in zip(actual, expected, strict=True)))
    return actual == expected


def publish(admin, client, settings, rows, corpus_hash, model_hash, name, sleep=time.sleep,
            *, allow_third_generation=False):
    if not re.fullmatch(r'corpus-[a-f0-9]{16}-[0-9]{10}', name):
        raise CorpusError('Use an owned, versioned index name')
    existing = list(admin.list_index_names())
    owned_limit = 3 if allow_third_generation else 2
    if name in existing or sum(index.startswith('corpus-') for index in existing) >= owned_limit or len(existing) >= 3:
        raise CorpusError('Review owned generations and available index slots before publication')
    expected = schema(name)
    admin.create_index(expected)
    actual = admin.get_index(name)
    if not schema_matches(actual.as_dict(), expected.as_dict()):
        raise CorpusError('Search schema verification failed')
    documents = [dict(row, corpus_hash=corpus_hash, model_hash=model_hash) for row in rows]
    sentinel = dict(id='manifest', kind='manifest', corpus_hash=corpus_hash, model_hash=model_hash,
                    content=json.dumps({'chunks': len(rows), 'format': INDEX_FORMAT}))
    documents.append(sentinel)
    for start in range(0, len(documents), 16):
        batch = documents[start:start + 16]
        results = client.upload_documents(batch)
        if (len(results) != len(batch) or any(result.succeeded is not True for result in results)
                or {result.key for result in results} != {row['id'] for row in batch}):
            raise CorpusError('Partial Search upload; active index unchanged')
    visible = False
    for attempt in range(5):
        stats = [admin.get_index_statistics(index) for index in [*existing, name]]
        if (sum(item['storage_size'] for item in stats) > 50_000_000
                or sum(item.get('vector_index_size', 0) for item in stats) > 25_000_000):
            raise CorpusError('Free index storage limit exceeded')
        if (client.get_document_count() == len(documents)
                and client.get_document('manifest').get('corpus_hash') == corpus_hash):
            found = list(client.search(search_text='*', filter="kind eq 'chunk'", select=['id']))
            if {row['id'] for row in found} == {row['id'] for row in rows}:
                visible = True
                break
        if attempt < 4:
            sleep(.5)
    if not visible:
        raise CorpusError('Search query visibility verification timed out; active index unchanged')
    endpoint, _, _, _ = search_settings(settings)
    return dict(format=INDEX_FORMAT, endpoint=endpoint, index=name, corpus_hash=corpus_hash,
                model_hash=model_hash, chunks=len(rows))


def main():
    parser = argparse.ArgumentParser(description='Billable, explicit reviewed-corpus ingestion to an inactive Search index')
    parser.add_argument('--root', type=Path, default=Path.cwd())
    parser.add_argument('--index', required=True)
    parser.add_argument('--receipt', type=Path, required=True, help='New receipt; activate separately via app configuration')
    parser.add_argument('--allow-third-generation', action='store_true',
                        help='Explicitly retain two owned baselines during a temporary third-index comparison')
    args = parser.parse_args()
    try:
        settings = dict(os.environ)
        if settings.get('AZURE_AUTH_MODE') != 'azure_cli':
            raise CorpusError('Ingestion requires explicit developer Azure CLI credentials')
        if args.receipt.exists():
            raise CorpusError('Do not overwrite an activation receipt')
        documents, corpus_hash = approved_corpus(args.root)
        rows = chunks(documents)
        _, _, model_hash = embedding_settings(settings)
        if settings.get('RAG_CORPUS_HASH') != corpus_hash or settings.get('RAG_MODEL_HASH') != model_hash:
            raise CorpusError('Reviewed corpus/model configuration mismatch')
        endpoint, *_ = search_settings(settings)
        identity = credential(settings)
        options = dict(api_version='2024-07-01', audience='https://search.azure.com', retry_total=0,
                       connection_timeout=2, read_timeout=15)
        admin = SearchIndexClient(endpoint, identity, **options)
        client = SearchClient(endpoint, args.index, identity, **options)
        rows, usage = vectors_for(create_embeddings(settings), settings, rows,
                                 args.root / 'backend/artifacts/embeddings.jsonl', tiktoken.get_encoding('cl100k_base'))
        receipt = publish(admin, client, settings, rows, corpus_hash, model_hash, args.index,
                          allow_third_generation=args.allow_third_generation)
        atomic_json(args.receipt, receipt)
        print(json.dumps({'index': args.index, 'embedding_tokens': usage, 'chunks': len(rows), 'activated': False}))
        return 0
    except Exception:
        print('Ingestion failed; active configuration unchanged. Check reviewed inputs, access, capacity and provider status. No automatic retry.')
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
