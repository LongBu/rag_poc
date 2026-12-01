"""Keyless Search access; clients never create or alter indexes during queries."""
import math
import re

from azure.identity import AzureCliCredential, ManagedIdentityCredential
from azure.search.documents import SearchClient
from azure.search.documents.models import VectorizedQuery

from .model import ModelConfigurationError, model_settings

SOURCE_FIELDS = ['id', 'document_id', 'title', 'content', 'url', 'location', 'kind', 'corpus_hash', 'model_hash']


def search_settings(settings):
    model_settings(settings)
    endpoint = settings.get('AZURE_SEARCH_ENDPOINT', '')
    index = settings.get('AZURE_SEARCH_INDEX', '')
    corpus = settings.get('RAG_CORPUS_HASH', '')
    model = settings.get('RAG_MODEL_HASH', '')
    if not (re.fullmatch(r'https://[a-z0-9][a-z0-9-]{1,58}[a-z0-9]\.search\.windows\.net/?', endpoint)
            and re.fullmatch(r'[a-z0-9][a-z0-9-]{1,126}[a-z0-9]', index)
            and '--' not in index
            and all(re.fullmatch(r'[a-f0-9]{64}', value) for value in (corpus, model))
            and not settings.get('AZURE_SEARCH_API_KEY')):
        raise ModelConfigurationError('Search settings are missing or invalid')
    return endpoint.rstrip('/'), index, corpus, model


def credential(settings):
    _, _, _, tenant, mode, client = model_settings(settings)
    if mode == 'managed_identity':
        return ManagedIdentityCredential(client_id=client, retry_total=0, connection_timeout=2, read_timeout=5)
    return AzureCliCredential(tenant_id=tenant, process_timeout=5)


def create_search(settings):
    endpoint, index, *_ = search_settings(settings)
    return SearchClient(endpoint, index, credential(settings), api_version='2024-07-01',
                        audience='https://search.azure.com', retry_total=0,
                        connection_timeout=2, read_timeout=15)


def vector(values, dimensions=1536):
    if (not isinstance(values, list) or len(values) != dimensions
            or any(type(v) not in (int, float) or not math.isfinite(v) for v in values)
            or not any(values)):
        raise ValueError('Invalid embedding vector')
    return values


def retrieve(client, settings, values, question):
    _, _, corpus, model = search_settings(settings)
    vector(values)
    if not isinstance(question, str) or not question.strip() or len(question) > 4000:
        raise ValueError('Invalid retrieval question')
    question.encode('utf-8')
    results = client.search(
        search_text=question, search_fields=['content'],
        vector_queries=[VectorizedQuery(vector=values, k_nearest_neighbors=50, fields='embedding', exhaustive=True)],
        filter=f"kind eq 'chunk' and corpus_hash eq '{corpus}' and model_hash eq '{model}'",
        select=SOURCE_FIELDS, top=4,
    )
    rows = []
    for ordinal, row in enumerate(results):
        score = row.get('@search.score')
        if (ordinal >= 4 or type(score) not in (int, float) or not math.isfinite(score)
                or not 0 < score <= 1 or row.get('kind') != 'chunk'
                or row.get('corpus_hash') != corpus or row.get('model_hash') != model
                or any(not isinstance(row.get(key), str) or not row[key] for key in SOURCE_FIELDS)):
            raise ValueError('Invalid Search result')
        rows.append(dict(row))
    rows.sort(key=lambda row: (-row['@search.score'], row['id']))
    remaining = 8000
    for row in rows:
        row['content'] = row['content'][:remaining]
        remaining -= len(row['content'])
    return [row for row in rows if row['content']]
