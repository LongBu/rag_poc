from types import SimpleNamespace as NS
from unittest.mock import Mock
import pytest
from bedrock_chat import embeddings
from bedrock_chat.model import ModelConfigurationError
from test_search import SETTINGS as SEARCH_SETTINGS

SETTINGS={**SEARCH_SETTINGS,'AZURE_EMBEDDING_DEPLOYMENT':'text-embedding-3-small',
 'AZURE_EMBEDDING_MODEL':'text-embedding-3-small','AZURE_EMBEDDING_VERSION':'1','AZURE_EMBEDDING_DIMENSIONS':'1536'}
TOKENIZER=Mock(encode=lambda text,**_:list(text))

def response(n=1):return NS(data=[NS(index=i,embedding=[1.]*1536) for i in range(n)],usage=NS(prompt_tokens=10))

@pytest.mark.parametrize('key',['AZURE_EMBEDDING_DEPLOYMENT','AZURE_EMBEDDING_MODEL','AZURE_EMBEDDING_VERSION','AZURE_EMBEDDING_DIMENSIONS'])
def test_bad_settings(key):
 with pytest.raises(ModelConfigurationError):embeddings.embedding_settings({**SETTINGS,key:'bad'})

def test_create(monkeypatch):
 factory,provider,credential=Mock(),Mock(),Mock()
 monkeypatch.setattr(embeddings,'AzureOpenAI',factory);monkeypatch.setattr(embeddings,'get_bearer_token_provider',provider);monkeypatch.setattr(embeddings,'credential',credential)
 embeddings.create_embeddings(SETTINGS)
 assert provider.call_args.args==(credential.return_value,'https://cognitiveservices.azure.com/.default')
 assert factory.call_args.kwargs['max_retries']==0 and factory.call_args.kwargs['api_key'] is None
 assert factory.call_args.kwargs['timeout'].connect==2 and factory.call_args.kwargs['timeout'].read==15

@pytest.mark.parametrize('texts',[[],None,[''],[None],['x'*8192],['x']*1601])
def test_invalid_inputs(texts):
 with pytest.raises(ValueError):embeddings.batches(texts,TOKENIZER)

def test_batch_limits():
 assert [len(g) for g in embeddings.batches(['x']*17,TOKENIZER)]==[16,1]
 assert [len(g) for g in embeddings.batches(['x'*8001]*2,TOKENIZER)]==[1,1]

def test_embed(monkeypatch):
 client=Mock();client.embeddings.create.side_effect=[response(16),response()]
 vectors,usage=embeddings.embed(client,SETTINGS,['x']*17,TOKENIZER)
 assert len(vectors)==17 and usage==20 and client.embeddings.create.call_count==2
 assert client.embeddings.create.call_args.kwargs['dimensions']==1536
 monkeypatch.setattr(embeddings.tiktoken,'get_encoding',lambda _:TOKENIZER)
 client.embeddings.create.side_effect=None;client.embeddings.create.return_value=response()
 assert embeddings.embed(client,SETTINGS,['x'])[1]==10

@pytest.mark.parametrize('kind',['count','tokens','index','duplicate','vector'])
def test_invalid_response(kind):
 data=response(2)
 if kind=='count':data.data.pop()
 elif kind=='tokens':data.usage.prompt_tokens=-1
 elif kind=='index':data.data[0].index=True
 elif kind=='duplicate':data.data[1].index=0
 else:data.data[0].embedding=[0.]*1536
 with pytest.raises(ValueError):embeddings.embed(Mock(embeddings=Mock(create=Mock(return_value=data))),SETTINGS,['x','y'],TOKENIZER)

def test_validate_before_any_calls():
 client=Mock()
 with pytest.raises(ValueError):embeddings.embed(client,SETTINGS,['good','x'*8192],TOKENIZER)
 client.embeddings.create.assert_not_called()
 client.embeddings.create.side_effect=TimeoutError()
 with pytest.raises(TimeoutError):embeddings.embed(client,SETTINGS,['x'],TOKENIZER)
 assert client.embeddings.create.call_count==1
