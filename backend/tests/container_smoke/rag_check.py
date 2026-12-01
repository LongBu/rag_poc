"""Exercise real grounding/retrieval inside the image with remote clients mocked."""
import json
import os
from pathlib import Path
from types import SimpleNamespace as NS
from langchain_core.messages import AIMessage
from bedrock_chat import rag
from bedrock_chat.corpus import approved_corpus, chunks

root = Path('/app')
documents, fingerprint = approved_corpus(root)
row = chunks(documents)[0]
settings = dict(os.environ, AZURE_SEARCH_ENDPOINT='https://synthetic.search.windows.net',
                AZURE_SEARCH_INDEX='corpus-synthetic', RAG_CORPUS_HASH=fingerprint,
                RAG_MODEL_HASH='b'*64)
row.update(corpus_hash=fingerprint, model_hash='b'*64)
row['@search.score'] = .03
obj = object.__new__(rag.GroundedAnswer)
obj.settings = settings
obj.documents = {entry['id']: (entry, text) for entry, text in documents}
obj.receipt = dict(corpus_hash=fingerprint, model_hash='b'*64, chunks=len(chunks(documents)))
obj.checked_until = 0
obj.search = NS(get_document=lambda _: dict(kind='manifest', corpus_hash=fingerprint,
    model_hash='b'*64, content=json.dumps(dict(format=4, chunks=obj.receipt['chunks']))),
    search=lambda **kwargs: [row])
obj.embedding_client = object()
seen = []
rag.embed = lambda client, settings, texts: (seen.extend(texts) or ([[1.] * 1536], 3))
obj.chat_client = NS(invoke=lambda messages: AIMessage(content='Supported fixture answer [1]',
    usage_metadata=dict(input_tokens=10, output_tokens=2, total_tokens=12)))
result = obj('Independent question', [{'user': 'ignored', 'assistant': 'ignored'}])
assert seen == ['Independent question']
assert result['sources'][0]['excerpt'] == row['content'][:400]
assert result['usage'] == dict(input_tokens=10, output_tokens=2, embedding_tokens=3)
obj.search.search = lambda **kwargs: []
assert obj('Unsupported question')['text'] == rag.ABSTENTION
print('Grounding, current-only embedding, citation excerpt and abstention verified offline')
