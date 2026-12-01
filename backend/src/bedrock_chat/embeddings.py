"""Bounded, explicit Azure OpenAI embedding calls with usage accounting."""
import hashlib
import json

from azure.identity import get_bearer_token_provider
import httpx
from openai import AzureOpenAI
import tiktoken

from .model import ModelConfigurationError, model_settings
from .search import credential, vector


def embedding_settings(settings):
    endpoint, _, version, *_ = model_settings(settings)
    deployment = settings.get('AZURE_EMBEDDING_DEPLOYMENT', '')
    name = settings.get('AZURE_EMBEDDING_MODEL', '')
    model_version = settings.get('AZURE_EMBEDDING_VERSION', '')
    dimensions = settings.get('AZURE_EMBEDDING_DIMENSIONS', '')
    if (deployment != 'text-embedding-3-small' or name != 'text-embedding-3-small'
            or model_version != '1' or str(dimensions) != '1536'):
        raise ModelConfigurationError('Embedding deployment metadata is missing or invalid')
    metadata = dict(endpoint=endpoint.rstrip('/'), deployment=deployment, model=name,
                    version=model_version, dimensions=1536)
    fingerprint = hashlib.sha256(json.dumps(metadata, sort_keys=True).encode()).hexdigest()
    return metadata, version, fingerprint


def create_embeddings(settings):
    metadata, version, _ = embedding_settings(settings)
    return AzureOpenAI(azure_endpoint=metadata['endpoint'], api_version=version,
                       azure_ad_token_provider=get_bearer_token_provider(
                           credential(settings), 'https://cognitiveservices.azure.com/.default'),
                       api_key=None, azure_ad_token=None, max_retries=0,
                       timeout=httpx.Timeout(15, connect=2))


def batches(texts, tokenizer):
    if not isinstance(texts, list) or not texts:
        raise ValueError('Embedding input must be a nonempty list')
    groups, group, tokens = [], [], 0
    for text in texts:
        if not isinstance(text, str) or not text.strip():
            raise ValueError('Invalid embedding input')
        count = len(tokenizer.encode(text, disallowed_special=()))
        if count > 8191:
            raise ValueError('Embedding input exceeds model token limit')
        if group and (len(group) == 16 or tokens + count > 16000):
            groups.append(group)
            group, tokens = [], 0
        group.append(text)
        tokens += count
    groups.append(group)
    if len(groups) > 100:
        raise ValueError('Embedding input exceeds batch limit')
    return groups


def embed(client, settings, texts, tokenizer=None):
    metadata, _, _ = embedding_settings(settings)
    tokenizer = tokenizer if tokenizer is not None else tiktoken.get_encoding('cl100k_base')
    groups = batches(texts, tokenizer)  # Validate every input before the first billable call.
    vectors, usage = [], 0
    for group in groups:
        response = client.embeddings.create(model=metadata['deployment'], input=group,
                                             dimensions=1536, encoding_format='float')
        rows = response.data
        count = response.usage.prompt_tokens
        if (not isinstance(rows, list) or len(rows) != len(group)
                or type(count) is not int or count < 0
                or any(type(row.index) is not int for row in rows)
                or sorted(row.index for row in rows) != list(range(len(group)))):
            raise ValueError('Invalid embedding response')
        vectors.extend(vector(row.embedding) for row in sorted(rows, key=lambda row: row.index))
        usage += count
    return vectors, usage
