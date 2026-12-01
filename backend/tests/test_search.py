from unittest.mock import Mock
import pytest
from bedrock_chat import search
from bedrock_chat.model import ModelConfigurationError
from test_model import SETTINGS as MODEL_SETTINGS

SETTINGS = {**MODEL_SETTINGS, 'AZURE_SEARCH_ENDPOINT': 'https://example-search.search.windows.net',
 'AZURE_SEARCH_INDEX': 'corpus-one', 'RAG_CORPUS_HASH': 'a'*64, 'RAG_MODEL_HASH': 'b'*64}

def row(ident='one', score=.03, **extra):
 return {'id':ident,'document_id':'app-auth','title':'Authentication','content':'Evidence','url':'/sources/app-auth',
 'location':'Owner access','kind':'chunk','corpus_hash':'a'*64,'model_hash':'b'*64,'@search.score':score,**extra}

@pytest.mark.parametrize('key,value', [('AZURE_SEARCH_ENDPOINT','https://evil.example'),('AZURE_SEARCH_INDEX','bad--index'),
 ('RAG_CORPUS_HASH','bad'),('RAG_MODEL_HASH','bad'),('AZURE_SEARCH_API_KEY','synthetic-secret')])
def test_settings_rejection(key,value):
 with pytest.raises(ModelConfigurationError):search.search_settings({**SETTINGS,key:value})

@pytest.mark.parametrize('hosted',[False,True])
def test_client(monkeypatch,hosted):
 cli,managed,factory=Mock(),Mock(),Mock()
 monkeypatch.setattr(search,'AzureCliCredential',cli);monkeypatch.setattr(search,'ManagedIdentityCredential',managed)
 monkeypatch.setattr(search,'SearchClient',factory)
 settings={**SETTINGS,'AZURE_AUTH_MODE':'managed_identity' if hosted else 'azure_cli','AZURE_CLIENT_ID':'00000000-0000-0000-0000-000000000004'}
 search.create_search(settings)
 args=factory.call_args
 assert args.kwargs==dict(api_version='2024-07-01',audience='https://search.azure.com',retry_total=0,connection_timeout=2,read_timeout=15)
 assert args.args[2] is (managed if hosted else cli).return_value
 assert (managed if hosted else cli).call_args.kwargs['client_id' if hosted else 'tenant_id']==settings['AZURE_CLIENT_ID' if hosted else 'AZURE_TENANT_ID']

@pytest.mark.parametrize('values',[[],[0]*1536,[True]*1536,[float('nan')]*1536,[float('inf')]*1536,'bad'])
def test_vector_rejection(values):
 with pytest.raises(ValueError):search.vector(values)

def test_retrieval():
 client=Mock(search=Mock(return_value=[row('z',content='z'*5000),row('a',content='a'*5000),row('weak',.01)]))
 results=search.retrieve(client,SETTINGS,[1.]*1536,'current question')
 assert [r['id'] for r in results]==['a','z'] and sum(len(r['content']) for r in results)==8000
 args=client.search.call_args.kwargs;query=args['vector_queries'][0]
 assert args['search_text']=='current question' and args['search_fields']==['content'] and args['top']==4 and query.k_nearest_neighbors==50 and query.exhaustive and query.fields=='embedding'
 assert 'a'*64 in args['filter'] and 'b'*64 in args['filter'] and 'embedding' not in args['select']
 client.search.return_value=[row('one',content='x'*8000),row('two',.02)]
 assert len(search.retrieve(client,SETTINGS,[1.]*1536,'current question'))==1

@pytest.mark.parametrize('bad',[row(score=float('nan')),row(score='bad'),row(score=0),row(kind='manifest'),row(corpus_hash='c'*64),row(model_hash='c'*64),row(title='')])
def test_bad_results(bad):
 with pytest.raises(ValueError):search.retrieve(Mock(search=Mock(return_value=[bad])),SETTINGS,[1.]*1536,'current question')

def test_limits_errors_and_empty():
 with pytest.raises(ValueError):search.retrieve(Mock(search=Mock(return_value=[row()]*5)),SETTINGS,[1.]*1536,'current question')
 for status in [401,403,404,429,504]:
  client=Mock(search=Mock(side_effect=RuntimeError(str(status))))
  with pytest.raises(RuntimeError):search.retrieve(client,SETTINGS,[1.]*1536,'current question')
  assert client.search.call_count==1
 assert search.retrieve(Mock(search=Mock(return_value=[])),SETTINGS,[1.]*1536,'current question')==[]


@pytest.mark.parametrize('question',[None,'','x'*4001,'\ud800'])
def test_bad_hybrid_question(question):
 client=Mock()
 with pytest.raises((ValueError,UnicodeError)):
  search.retrieve(client,SETTINGS,[1.]*1536,question)
 client.search.assert_not_called()

def test_hybrid_scores_rank_without_answerability_cutoff():
 client=Mock(search=Mock(return_value=[row('strong',.03),row('weak',.001)]))
 assert [r['id'] for r in search.retrieve(client,SETTINGS,[1.]*1536,'question')]==['strong','weak']
 assert len(search.search_settings({**SETTINGS,'RAG_SEARCH_THRESHOLD':'.99'}))==4
