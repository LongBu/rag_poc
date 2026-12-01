import json
from types import SimpleNamespace as NS
from unittest.mock import Mock
import pytest
from bedrock_chat import ingest
from bedrock_chat.corpus import CorpusError
from test_embeddings import SETTINGS, TOKENIZER

NAME='corpus-aaaaaaaaaaaaaaaa-1700000000'

def rows():return [dict(id='chunk-one',content='Evidence',kind='chunk')]

def clients():
 admin=Mock();admin.list_index_names.return_value=[];admin.get_index.return_value=ingest.schema(NAME)
 admin.get_index_statistics.return_value=dict(storage_size=100,vector_index_size=100)
 client=Mock();client.upload_documents.side_effect=lambda batch:[NS(key=row['id'],succeeded=True) for row in batch]
 client.get_document_count.return_value=2;client.get_document.return_value={'corpus_hash':'a'*64}
 client.search.return_value=[{'id':'chunk-one'}]
 return admin,client

def test_atomic_and_schema(tmp_path):
 path=tmp_path/'receipt.json';ingest.atomic_json(path,{'safe':'value'})
 assert json.loads(path.read_text())=={'safe':'value'}
 assert path.stat().st_mode & 0o077==0
 fields={f.name:f for f in ingest.schema(NAME).fields}
 assert fields['id'].key and fields['embedding'].vector_search_dimensions==1536
 assert fields['kind'].filterable and fields['embedding'].vector_search_profile_name=='exhaustive-cosine'
 assert all(fields[name].searchable for name in ['title','content','location'])
 assert not fields['url'].searchable and not fields['kind'].searchable


def test_artifact_reuse_and_model_change(tmp_path,monkeypatch):
 values=[[1.]*1536];embedding=Mock(return_value=(values,9));monkeypatch.setattr(ingest,'embed',embedding)
 artifact=tmp_path/'vectors.jsonl'
 result,usage=ingest.vectors_for(Mock(),SETTINGS,rows(),artifact,TOKENIZER)
 assert result[0]['embedding']==values[0] and usage==9
 assert ingest.vectors_for(Mock(),SETTINGS,rows(),artifact,TOKENIZER)[1]==0
 assert embedding.call_count==1
 lines=artifact.read_text().splitlines();artifact.write_text('\n'.join([lines[0],lines[1],lines[1]])+'\n')
 with pytest.raises(CorpusError):ingest.vectors_for(Mock(),SETTINGS,rows(),artifact,TOKENIZER)
 artifact.write_text(json.dumps({'format':0})+'\n')
 assert ingest.vectors_for(Mock(),SETTINGS,rows(),artifact,TOKENIZER)[1]==9


def test_publish_and_visibility():
 admin,client=clients();sleep=Mock()
 client.get_document_count.side_effect=[0,2]
 receipt=ingest.publish(admin,client,SETTINGS,rows(),'a'*64,'b'*64,NAME,sleep)
 assert receipt['index']==NAME and receipt['chunks']==1 and sleep.call_count==1
 assert client.upload_documents.call_count==1
 assert not admin.delete_index.called

@pytest.mark.parametrize('kind',['name','existing','slots','total','schema','upload','keys','storage','vector','visibility','query'])
def test_publication_failures(kind):
 admin,client=clients();name=NAME
 if kind=='name':name='unowned'
 elif kind=='existing':admin.list_index_names.return_value=[NAME]
 elif kind=='slots':admin.list_index_names.return_value=['corpus-one','corpus-two']
 elif kind=='total':admin.list_index_names.return_value=['other-a','other-b','other-c']
 elif kind=='schema':admin.get_index.return_value=ingest.schema('different')
 elif kind=='upload':client.upload_documents.side_effect=lambda _:[NS(key='chunk-one',succeeded=False)]
 elif kind=='keys':client.upload_documents.side_effect=lambda _:[NS(key='bad',succeeded=True)]*2
 elif kind=='storage':admin.get_index_statistics.return_value['storage_size']=50_000_001
 elif kind=='vector':admin.get_index_statistics.return_value['vector_index_size']=25_000_001
 elif kind=='query':client.search.return_value=[]
 else:client.get_document_count.return_value=0
 with pytest.raises(CorpusError):ingest.publish(admin,client,SETTINGS,rows(),'a'*64,'b'*64,name,Mock())
 assert not admin.delete_index.called


def test_cli(tmp_path,monkeypatch,capsys):
 for key,value in SETTINGS.items():monkeypatch.setenv(key,value)
 monkeypatch.setattr(ingest,'approved_corpus',lambda _:([], 'a'*64))
 monkeypatch.setattr(ingest,'chunks',lambda _:rows())
 monkeypatch.setattr(ingest,'embedding_settings',lambda _:({},'version','b'*64))
 monkeypatch.setattr(ingest,'credential',Mock());monkeypatch.setattr(ingest,'SearchIndexClient',Mock());monkeypatch.setattr(ingest,'SearchClient',Mock())
 monkeypatch.setattr(ingest,'create_embeddings',Mock());monkeypatch.setattr(ingest.tiktoken,'get_encoding',Mock())
 monkeypatch.setattr(ingest,'vectors_for',Mock(return_value=(rows(),10)))
 monkeypatch.setattr(ingest,'publish',Mock(return_value={'index':NAME}))
 receipt=tmp_path/'receipt.json'
 monkeypatch.setattr('sys.argv',['ingest','--root',str(tmp_path),'--index',NAME,'--receipt',str(receipt)])
 assert ingest.main()==0 and json.loads(capsys.readouterr().out)['activated'] is False
 assert ingest.publish.call_args.kwargs=={'allow_third_generation':False}
 assert ingest.main()==1
 receipt.unlink();monkeypatch.setenv('RAG_CORPUS_HASH','bad');assert ingest.main()==1
 monkeypatch.setenv('AZURE_AUTH_MODE','managed_identity');assert ingest.main()==1


def test_module_entry(tmp_path,monkeypatch):
 import runpy
 monkeypatch.setattr('sys.argv',['ingest','--index',NAME,'--receipt',str(tmp_path/'receipt')])
 monkeypatch.setenv('AZURE_AUTH_MODE','invalid')
 with pytest.raises(SystemExit) as error:runpy.run_module('bedrock_chat.ingest',run_name='__main__')
 assert error.value.code==1


def test_combined_free_storage_limit():
 admin,client=clients();admin.list_index_names.return_value=['active-index']
 admin.get_index_statistics.return_value['storage_size']=26_000_000
 with pytest.raises(CorpusError):
  ingest.publish(admin,client,SETTINGS,rows(),'a'*64,'b'*64,NAME,Mock())
 assert admin.get_index_statistics.call_count==2 and not admin.delete_index.called


def test_service_schema_defaults():
 expected=ingest.schema(NAME).as_dict()
 actual=json.loads(json.dumps(expected));actual['etag']='provider metadata'
 actual['fields'][1]['retrievable']=True
 assert ingest.schema_matches(actual,expected)
 for actual,expected in [(None,{}),({}, {'missing':True}), (None,[]), ([1],[]), ([2],[1])]:
  assert not ingest.schema_matches(actual,expected)


def test_explicit_third_generation_preserves_baselines():
 admin,client=clients();admin.list_index_names.return_value=['corpus-old','corpus-baseline']
 receipt=ingest.publish(admin,client,SETTINGS,rows(),'a'*64,'b'*64,NAME,Mock(),allow_third_generation=True)
 assert receipt['index']==NAME and admin.get_index_statistics.call_count==3
 admin.delete_index.assert_not_called()
 admin,client=clients();admin.list_index_names.return_value=['corpus-old','corpus-baseline','other']
 with pytest.raises(CorpusError):
  ingest.publish(admin,client,SETTINGS,rows(),'a'*64,'b'*64,NAME,Mock(),allow_third_generation=True)
 admin.create_index.assert_not_called();admin.delete_index.assert_not_called()
