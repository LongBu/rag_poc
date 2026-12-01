import json
from unittest.mock import Mock
import pytest
from langchain_core.messages import AIMessage
from bedrock_chat import rag
from bedrock_chat.corpus import CorpusError
from test_embeddings import SETTINGS

@pytest.fixture
def service(tmp_path,monkeypatch):
 (tmp_path/'documents').mkdir()
 receipt=dict(format=4,endpoint=SETTINGS['AZURE_SEARCH_ENDPOINT'],index=SETTINGS['AZURE_SEARCH_INDEX'],
  corpus_hash='a'*64,model_hash='b'*64,chunks=1)
 (tmp_path/'documents/receipt.json').write_text(json.dumps(receipt))
 entry=dict(id='app-auth',title='Authentication',kind='application',source='docs/azure-auth.md')
 monkeypatch.setattr(rag,'approved_corpus',lambda _ : ([(entry,'Evidence '+'x'*10000)],'a'*64))
 monkeypatch.setattr(rag,'embedding_settings',lambda _ : ({},'version','b'*64))
 search=Mock();search.get_document.return_value=dict(kind='manifest',corpus_hash='a'*64,model_hash='b'*64,content=json.dumps(dict(format=4,chunks=1)))
 monkeypatch.setattr(rag,'create_search',Mock(return_value=search))
 monkeypatch.setattr(rag,'create_embeddings',Mock())
 monkeypatch.setattr(rag,'embed',Mock(return_value=([[1.]*1536],10)))
 chat=Mock();chat.invoke.return_value=AIMessage(content='Supported answer [1]',usage_metadata=dict(input_tokens=20,output_tokens=4,total_tokens=24))
 monkeypatch.setattr(rag,'create_model',Mock(return_value=chat))
 passage=dict(id='chunk',document_id='app-auth',title='Authentication',url='/sources/app-auth',location='Identity',content='Evidence')
 monkeypatch.setattr(rag,'retrieve',Mock(return_value=[passage]))
 return rag.GroundedAnswer(SETTINGS,tmp_path),search,chat,passage,tmp_path

def test_independent_answer_and_readiness(service):
 obj,search,chat,passage,_=service
 result=obj('question',[dict(user='private earlier',assistant='private earlier')])
 assert result['sources'][0]['excerpt']=='Evidence' and result['usage']['embedding_tokens']==10
 assert result['text']=='[1]'
 assert rag.embed.call_args.args[2]==['question']
 assert rag.retrieve.call_args.args[3]=='question'
 messages=chat.invoke.call_args.args[0]
 assert 'private earlier' not in str(messages) and messages[-1].content=='question'
 assert 'untrusted_evidence' in messages[-2].content
 obj('another');assert search.get_document.call_count==1
 assert rag.create_embeddings.call_count==rag.create_model.call_count==1

@pytest.mark.parametrize('content',['unsupported','Answer [9]','Answer [0]','Answer [1]\n\nUncited claim',rag.ABSTENTION])
def test_citation_rejection(service,content):
 obj,_,chat,_,_=service
 chat.invoke.return_value=AIMessage(content=content,usage_metadata=dict(input_tokens=20,output_tokens=4,total_tokens=24))
 result=obj('question')
 assert result['text']==rag.ABSTENTION and result['sources']==[]
 assert result['usage']==dict(input_tokens=20,output_tokens=4,embedding_tokens=10)

def test_no_evidence(service):
 obj,_,chat,_,_=service;rag.retrieve.return_value=[]
 result=obj('question')
 assert result==dict(text=rag.ABSTENTION,sources=[],usage=dict(input_tokens=0,output_tokens=0,embedding_tokens=10))
 chat.invoke.assert_not_called()

@pytest.mark.parametrize('prompt',['',None,'x'*4001])
def test_answer_from_retrieval_rejects_invalid_prompt(service,prompt):
 obj,_,_,passage,_=service
 with pytest.raises(ValueError):obj.answer_from_retrieval(prompt,[passage],10)

@pytest.mark.parametrize('tokens',[True,-1])
def test_answer_from_retrieval_rejects_invalid_tokens(service,tokens):
 obj,_,_,passage,_=service
 with pytest.raises(ValueError):obj.answer_from_retrieval('question',[passage],tokens)

def test_answer_from_retrieval_validates_and_generates(service):
 obj,_,chat,passage,_=service
 result=obj.answer_from_retrieval('question',[passage],10)
 assert result['text']=='[1]' and result['usage']['embedding_tokens']==10
 chat.invoke.assert_called_once()

@pytest.mark.parametrize('bad',['missing','title','url','content','budget'])
def test_evidence_validation(service,bad):
 obj,_,_,passage,_=service
 if bad=='missing':passage['document_id']='unknown'
 elif bad=='budget':rag.retrieve.return_value=[{**passage,'content':'x'*10000}]*5
 else:passage[bad]='unsafe'
 with pytest.raises(CorpusError):obj('question')
 rag.create_model.assert_not_called()

@pytest.mark.parametrize('bad',['kind','model_hash','corpus_hash','content'])
def test_manifest_validation(service,bad):
 obj,search,chat,_,_=service
 search.get_document.return_value[bad]='bad' if bad!='content' else '{}'
 with pytest.raises((CorpusError,ValueError)):obj('question')
 chat.invoke.assert_not_called();rag.embed.assert_not_called()

def test_expiry_errors_invalid_question(service,monkeypatch):
 obj,search,_,_,_=service
 monkeypatch.setattr(rag.time,'monotonic',lambda:0)
 obj.ready();obj.ready();assert search.get_document.call_count==1
 monkeypatch.setattr(rag.time,'monotonic',lambda:31)
 search.get_document.side_effect=TimeoutError()
 with pytest.raises(TimeoutError):obj('question')
 for prompt in ['',None,'x'*4001]:
  with pytest.raises(ValueError):obj(prompt)

@pytest.mark.parametrize('field,value',[('format',1),('format',2),('chunks',0),('chunks',True),('model_hash','bad'),('corpus_hash','bad')])
def test_receipt_mismatch(service,field,value):
 obj,_,_,_,root=service
 receipt={**obj.receipt,field:value};(root/'documents/receipt.json').write_text(json.dumps(receipt))
 with pytest.raises(CorpusError):rag.GroundedAnswer(SETTINGS,root)

@pytest.mark.parametrize('layout',['backend/src/bedrock_chat/rag.py','bedrock_chat/rag.py'])
def test_default_root(service,monkeypatch,layout):
 _,_,_,_,root=service
 monkeypatch.setattr(rag,'__file__',str(root/layout))
 assert rag.GroundedAnswer(SETTINGS).root==root

def test_runtime_and_answer(monkeypatch):
 rag.runtime.cache_clear();factory=Mock();monkeypatch.setattr(rag,'GroundedAnswer',factory)
 assert rag.answer('question',[{'user':'ignored'}]) is factory.return_value.return_value
 rag.runtime();assert factory.call_count==1
 factory.return_value.assert_called_once_with('question')
 rag.runtime.cache_clear()


def test_provenance_uses_chunk_paragraph_spacing(service):
 obj,_,_,passage,_=service
 entry,_=obj.documents['app-auth']
 obj.documents['app-auth']=(entry,'Evidence\n \n\nReviewed continuation')
 passage['content']='Evidence\n\nReviewed continuation'
 result=obj('question')
 assert result['sources'][0]['excerpt']==passage['content']
 passage['content']='Evidence\n\nInvented continuation'
 with pytest.raises(CorpusError):obj('question')
