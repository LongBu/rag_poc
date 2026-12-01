import copy
import hashlib
import json
from pathlib import Path
import random
from unittest.mock import Mock
import pytest
from bedrock_chat import evaluate
from bedrock_chat.corpus import approved_corpus, CorpusError
from bedrock_chat.rag import ABSTENTION
from test_embeddings import SETTINGS

ROOT=Path(__file__).resolve().parents[2]

def frozen():return evaluate.load_cases(ROOT)

def results(data):
 rows=[]
 for case in data['cases']:
  evidence=[dict(document_id=e['document_id'],location=e['location'],content=e['quote']) for e in case['expected']]
  answer=dict(text=ABSTENTION if case['set']=='negative' else 'Supported [1]',sources=[] if case['set']=='negative' else [{'citation':1}],usage={})
  rows.append(dict(id=case['id'],retrieved=evidence,answer=answer))
 return rows

def reviews(rows):return [dict(id=r['id'],answer_hash=evaluate.answer_hash(r['answer']),all_substantive_claims_supported=True) for r in rows if r['answer']['sources']]

def frozen_heldout(data,root=ROOT,seed=24112026,extra_chunk_ids=()):
 docs,fingerprint=approved_corpus(root)
 kinds={entry['id']:entry['kind'] for entry,_ in docs}
 excluded={('app-rag','How answers are generated'),('app-readme','Personal Azure chat'),
  ('app-costs','Budget and release gate'),('app-auth','Historical migration verification and remaining work'),
  ('app-auth','Runtime inputs'),('app-auth','Backend Entra token contract'),
  ('app-infrastructure','Application Terraform resources'),
  ('app-web','Same-origin Flask shell and privacy headers')}
 chunks={row['id']:row for row in evaluate.eligible_chunks(docs)}
 support_ids={ident for ident,row in chunks.items()
  if any(evaluate.matches(row,e) for case in data['cases'] for e in case['expected'])}
 populations={family:[row['id'] for row in chunks.values() if kinds[row['document_id']]==family
  and row['id'] not in extra_chunk_ids and row['id'] not in support_ids
  and (row['document_id'],row['location']) not in excluded
  and not (family=='application' and row['document_id']=='app-readme' and row['location']=='Offline checks')]
  for family in ('application','microsoft-learn')}
 rng=random.Random(seed)
 selected={family:[row['id'] for row in rng.sample([chunks[ident] for ident in populations[family]],10)]
  for family in ('application','microsoft-learn')}
 cases=[]
 for family in ('application','microsoft-learn'):
  for ident in selected[family]:
   row=chunks[ident];number=len(cases)+1
   cases.append(dict(id=f'heldout-v3-{number:02d}',set='heldout',category=family,
    question=f'What does sampled {family} passage {number} state?',sampled_chunk_id=ident,
    expected=[dict(document_id=row['document_id'],location=row['location'],quote=row['content'][:80])]))
 digest=lambda value:hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
 development=[case for case in data['cases'] if case['set'] in {'curated','negative'}]
 previous=[case for case in data['cases'] if case['set']=='heldout']
 exclusions=['exact passages supporting the frozen curated and original held-out cases',
   'app-rag / How answers are generated (previous live demonstration question)',
  'sections containing superseded deployment/configuration details in app-readme, app-costs, app-auth, app-infrastructure and app-web',
   'app-readme / Offline checks (legacy Pipenv instructions do not match current uv packaging)']
 if extra_chunk_ids: exclusions.append('chunks selected by prior exposed held-out sets')
 sampling=dict(seed=seed,
  method='one random.Random(seed); sample 10 eligible passages per family, application then Microsoft Learn',
  exclusions=exclusions,excluded_chunk_ids=list(extra_chunk_ids),
  excluded_chunk_ids_reason='chunks selected by prior exposed held-out sets' if extra_chunk_ids else '',
  excluded_chunk_ids_sha256=digest(list(extra_chunk_ids)),
  eligible_population_count={key:len(value) for key,value in populations.items()},
  eligible_population_sha256={key:digest(value) for key,value in populations.items()},
  selected_chunk_ids=selected)
 frozen=dict(format_version=1,set_id='test-heldout',corpus_hash=fingerprint,
  development_cases_sha256=digest(development),previous_heldout_cases_sha256=digest(previous),
  cases_sha256=digest(cases),sampling=sampling,cases=cases)
 return frozen

def write_json(path,value):
 path.write_text(json.dumps(value,ensure_ascii=False))

def refresh_cases_hash(frozen):
 frozen['cases_sha256']=hashlib.sha256(json.dumps(frozen['cases'],sort_keys=True,ensure_ascii=False).encode()).hexdigest()

def test_frozen_counts_and_sampling():
 data=frozen();assert len(data['cases'])==50
 assert len(data['sampling']['selected'])==20 and len(data['sampling']['eligible_population'])==139
 assert {c['category'] for c in data['cases'] if c['set']=='curated'}=={'application','microsoft-learn'}
 assert len({c['question'] for c in data['cases']})==50

def test_rebound_corpus_keeps_historical_sampling_and_ignores_exposed_heldout(tmp_path,monkeypatch):
 data=frozen()
 heldout=next(case for case in data['cases'] if case['set']=='heldout')
 heldout['question']=None;heldout['expected'][0]['quote']='stale'
 (tmp_path/'documents/evaluation').mkdir(parents=True)
 (tmp_path/'documents/evaluation/cases.json').write_text(json.dumps(data))
 docs,fingerprint=approved_corpus(ROOT)
 monkeypatch.setattr(evaluate,'approved_corpus',lambda _: (docs,fingerprint))
 rebound=evaluate.load_cases(tmp_path)
 assert rebound['corpus_hash']==fingerprint
 assert rebound['sampling_corpus_hash']!=fingerprint

@pytest.mark.parametrize('change',['hash','counts','population','selection','sampled','question','expected','category'])
def test_invalid_frozen_cases(tmp_path,monkeypatch,change):
 data=frozen();docs,fingerprint=approved_corpus(ROOT)
 if change=='hash':data['corpus_hash']='bad'
 elif change=='counts':data['cases'].pop()
 elif change=='population':data['sampling']['eligible_population']=[]
 elif change=='selection':data['sampling']['selected']=[]
 elif change=='sampled':data['cases'][0]['sampled_chunk_id']='bad'
 elif change=='question':data['cases'][0]['question']=''
 elif change=='expected':data['cases'][0]['expected'][0]['quote']='missing evidence'
 else:data['cases'][20]['category']='microsoft-learn'
 (tmp_path/'documents/evaluation').mkdir(parents=True)
 (tmp_path/'documents/evaluation/cases.json').write_text(json.dumps(data))
 monkeypatch.setattr(evaluate,'approved_corpus',lambda _: (docs,fingerprint))
 with pytest.raises(CorpusError):evaluate.load_cases(tmp_path)

def test_summary_targets_and_claim_review():
 data=frozen();rows=results(data);review=reviews(rows)
 report=evaluate.summary(data,rows,review)
 assert report['quality_targets_met'] and report['metrics']['heldout']['passed']==20
 assert evaluate.summary(data,rows,[])['claim_reviews_pending']
 rows[20]['answer']=dict(text=ABSTENTION,sources=[],usage={})
 assert evaluate.summary(data,rows,review)['quality_targets_met']
 rows=results(data)
 for index in [20,21]:rows[index]['retrieved']=[]
 assert evaluate.summary(data,rows,review)['quality_targets_met']
 rows[22]['retrieved']=[]
 assert not evaluate.summary(data,rows,review)['quality_targets_met']
 with pytest.raises(CorpusError):evaluate.summary(data,rows[:-1],review)

@pytest.mark.parametrize('change',['curated','negative','claim','hash','citation'])
def test_failure_gates(change):
 data=frozen();rows=results(data);review=reviews(rows)
 if change=='curated':rows[0]['retrieved']=[]
 elif change=='negative':rows[-1]['answer']['text']='Unsupported answer'
 elif change=='claim':review[0]['all_substantive_claims_supported']=False
 elif change=='hash':review[0]['answer_hash']='bad'
 else:
  rows[0]['answer']['sources']=[];review[0]['answer_hash']=evaluate.answer_hash(rows[0]['answer'])
 assert not evaluate.summary(data,rows,review)['quality_targets_met']

def test_frozen_replacement_heldout_file(tmp_path):
 data=frozen();path=tmp_path/'heldout.json';write_json(path,frozen_heldout(data))
 selected=evaluate.use_heldout_file(ROOT,data,path)
 assert selected['heldout_set_id']=='test-heldout'
 assert len(selected['cases'])==50 and all(c['id'].startswith('heldout-v3-') for c in selected['cases'][-20:])

def test_replacement_excludes_prior_exposed_chunks(tmp_path):
 data=frozen();docs,_=approved_corpus(ROOT)
 excluded={('app-rag','How answers are generated'),('app-readme','Personal Azure chat'),
  ('app-costs','Budget and release gate'),('app-auth','Historical migration verification and remaining work'),
  ('app-auth','Runtime inputs'),('app-auth','Backend Entra token contract'),
  ('app-infrastructure','Application Terraform resources'),
  ('app-web','Same-origin Flask shell and privacy headers')}
 chunks={row['id']:row for row in evaluate.eligible_chunks(docs)}
 support_ids={ident for ident,row in chunks.items()
  if any(evaluate.matches(row,e) for case in data['cases'] for e in case['expected'])}
 candidate=next(row for row in evaluate.eligible_chunks(docs)
  if row['id'] not in support_ids and (row['document_id'],row['location']) not in excluded
  and not(row['document_id']=='app-readme' and row['location']=='Offline checks'))
 extra=[candidate['id']]
 replacement=frozen_heldout(data,extra_chunk_ids=extra)
 path=tmp_path/'heldout.json';write_json(path,replacement)
 selected=evaluate.use_heldout_file(ROOT,data,path)
 assert candidate['id'] not in replacement['sampling']['selected_chunk_ids']['application']

@pytest.mark.parametrize('field',[
 'format_version','set_id','corpus_hash','development_cases_sha256','previous_heldout_cases_sha256',
 'cases_sha256','sampling.method','sampling.exclusions','sampling.eligible_population_count',
 'sampling.eligible_population_sha256','sampling.selected_chunk_ids',
 'sampling.excluded_chunk_ids'])
def test_replacement_heldout_rejects_changed_provenance(tmp_path,field):
 data=frozen();replacement=frozen_heldout(data)
 if field == 'set_id':replacement[field]=''
 elif field.startswith('sampling.'):
  replacement['sampling'][field.split('.',1)[1]]='altered'
 else:replacement[field]='altered'
 path=tmp_path/'heldout.json';write_json(path,replacement)
 with pytest.raises(CorpusError):evaluate.use_heldout_file(ROOT,data,path)

@pytest.mark.parametrize('change',[
 'set','question_type','question_blank','question_long','empty_expected','multiple_expected',
 'missing_chunk','unselected_chunk','wrong_document','wrong_location','wrong_quote'])
def test_replacement_heldout_rejects_invalid_case(tmp_path,change):
 data=frozen();replacement=frozen_heldout(data);case=replacement['cases'][0]
 if change=='set':case['set']='curated'
 elif change=='question_type':case['question']=None
 elif change=='question_blank':case['question']='  '
 elif change=='question_long':case['question']='x'*4001
 elif change=='empty_expected':case['expected']=[]
 elif change=='multiple_expected':case['expected']*=2
 elif change=='missing_chunk':case['sampled_chunk_id']='missing'
 elif change=='unselected_chunk':
  selected_ids=set(replacement['sampling']['selected_chunk_ids']['application']+
   replacement['sampling']['selected_chunk_ids']['microsoft-learn'])
  case['sampled_chunk_id']=next(row['id'] for row in evaluate.eligible_chunks(approved_corpus(ROOT)[0])
   if row['id'] not in selected_ids)
 elif change=='wrong_document':case['expected'][0]['document_id']='wrong'
 elif change=='wrong_location':case['expected'][0]['location']='wrong'
 else:case['expected'][0]['quote']='invented'
 refresh_cases_hash(replacement)
 path=tmp_path/'heldout.json';write_json(path,replacement)
 with pytest.raises(CorpusError):evaluate.use_heldout_file(ROOT,data,path)

def test_replacement_heldout_rejects_development_overlap(tmp_path):
 data=frozen();replacement=frozen_heldout(data)
 replacement['cases'][0]['question']=data['cases'][0]['question'];refresh_cases_hash(replacement)
 path=tmp_path/'heldout.json';write_json(path,replacement)
 with pytest.raises(CorpusError):evaluate.use_heldout_file(ROOT,data,path)

def test_live_calls_are_explicit_and_bounded(monkeypatch):
 data=frozen();service=Mock();service.answer_from_retrieval.return_value={'text':ABSTENTION,'sources':[],'usage':{}}
 monkeypatch.setattr(evaluate,'create_embeddings',Mock())
 monkeypatch.setattr(evaluate,'embed',Mock(return_value=([[1.]*1536],5)))
 monkeypatch.setattr(evaluate,'retrieve',Mock(return_value=[]))
 events=[];rows=evaluate.live_run(service,data,SETTINGS,checkpoint=lambda rows,**meta:events.append((len(rows),meta)))
 assert len(rows)==50 and service.ready.call_count==50 and service.answer_from_retrieval.call_count==50
 assert evaluate.create_embeddings.call_count==1 and evaluate.embed.call_count==50
 assert events[-1]==(50,{})
 assert all(r['retrieval_embedding_tokens']==5 for r in rows)
 assert len(evaluate.live_run(service,dict(cases=data['cases'][:1]),SETTINGS))==1
 service.ready.side_effect=RuntimeError('synthetic')
 with pytest.raises(RuntimeError):evaluate.live_run(service,dict(cases=data['cases'][:1]),SETTINGS,
  checkpoint=lambda rows,**meta:events.append((len(rows),meta)))
 assert events[-1]==(0,{'failed_case':data['cases'][0]['id'],'error_type':'RuntimeError'})
 with pytest.raises(RuntimeError):evaluate.live_run(service,dict(cases=data['cases'][:1]),SETTINGS)
 with pytest.raises(CorpusError):evaluate.live_run(service,data,{**SETTINGS,'AZURE_AUTH_MODE':'managed_identity'})

def test_cli_inspection_and_artifact_scoring(tmp_path,monkeypatch,capsys):
 data=frozen();rows=results(data)
 monkeypatch.setattr(evaluate,'load_cases',lambda _:data)
 monkeypatch.setattr('sys.argv',['evaluate']);assert evaluate.main()==0
 assert json.loads(capsys.readouterr().out)['live_acceptance'] is False
 artifact=tmp_path/'results.json';artifact.write_text(json.dumps(dict(kind='synthetic',corpus_hash=data['corpus_hash'],results=rows)))
 review=tmp_path/'reviews.json';review.write_text(json.dumps(reviews(rows)))
 monkeypatch.setattr('sys.argv',['evaluate','--results',str(artifact),'--reviews',str(review)])
 assert evaluate.main()==0
 report=json.loads(capsys.readouterr().out);assert report['quality_targets_met'] and not report['live_acceptance']
 monkeypatch.setattr('sys.argv',['evaluate','--results',str(artifact)])
 assert evaluate.main()==0 and json.loads(capsys.readouterr().out)['claim_reviews_pending']
 artifact.write_text(json.dumps(dict(kind='synthetic',corpus_hash='bad',results=rows)))
 assert evaluate.main()==1

def test_cli_live_requires_new_output(tmp_path,monkeypatch,capsys):
 data=frozen();monkeypatch.setattr(evaluate,'load_cases',lambda _:data)
 monkeypatch.setattr(evaluate,'GroundedAnswer',Mock());monkeypatch.setattr(evaluate,'live_run',Mock(return_value=results(data)))
 heldout=tmp_path/'heldout.json';heldout.write_text('{}')
 monkeypatch.setattr(evaluate,'use_heldout_file',lambda root,current,path:dict(current,heldout_set_id='fixture-heldout'))
 output=tmp_path/'live.json'
 monkeypatch.setattr('sys.argv',['evaluate','--live','--output',str(output)]);assert evaluate.main()==1
 monkeypatch.setattr('sys.argv',['evaluate','--live','--heldout-file',str(heldout),'--output',str(output)])
 assert evaluate.main()==0 and json.loads(output.read_text())['kind']=='live'
 assert evaluate.main()==1

def test_module_entry(monkeypatch):
 import runpy
 monkeypatch.setattr('sys.argv',['evaluate','--root','/missing-corpus'])
 with pytest.raises(SystemExit) as error:runpy.run_module('bedrock_chat.evaluate',run_name='__main__')
 assert error.value.code==1


def test_curated_only_keeps_heldout_unseen(tmp_path,monkeypatch,capsys):
 data=frozen();monkeypatch.setattr(evaluate,'load_cases',lambda _:data)
 monkeypatch.setattr(evaluate,'GroundedAnswer',Mock())
 def run(service,selection,settings,checkpoint=None):
  assert len(selection['cases'])==20 and all(c['set']=='curated' for c in selection['cases'])
  rows=results(selection)
  if checkpoint:checkpoint(rows)
  return rows
 monkeypatch.setattr(evaluate,'live_run',run)
 monkeypatch.setattr('sys.argv',['evaluate','--curated-only'])
 assert evaluate.main()==1;capsys.readouterr()
 monkeypatch.setattr('sys.argv',['evaluate','--live','--curated-only','--output',str(tmp_path/'calibration.json')])
 assert evaluate.main()==0
 report=json.loads(capsys.readouterr().out)
 assert report['checks']['curated']==dict(passed=20,total=20,failed_ids=[]) and not report['live_acceptance']

@pytest.mark.parametrize('flags',[
 ['--heldout-file','heldout.json','--curated-only','--live','--output','out.json'],
 ['--curated-only','--development-only','--live','--output','out.json'],
 ['--receipt','receipt.json'],
 ['--development-only','--live','--output','out.json'],
])
def test_cli_rejects_invalid_evaluation_options(monkeypatch,capsys,flags):
 data=frozen();monkeypatch.setattr(evaluate,'load_cases',lambda _:data)
 monkeypatch.setattr('sys.argv',['evaluate',*flags])
 assert evaluate.main()==1
 assert capsys.readouterr().out.startswith('Evaluation failed;')

def test_cli_development_reports_failed_ids(tmp_path,monkeypatch,capsys):
 data=frozen();monkeypatch.setattr(evaluate,'load_cases',lambda _:data)
 monkeypatch.setattr(evaluate,'GroundedAnswer',Mock())
 def run(service,selection,settings,checkpoint=None):
  rows=results(selection);rows[0]['retrieved']=[];rows[-1]['answer']['text']='unsupported'
  if checkpoint:checkpoint(rows)
  return rows
 monkeypatch.setattr(evaluate,'live_run',run)
 receipt=tmp_path/'receipt.json';receipt.write_text('{}')
 output=tmp_path/'development.json'
 monkeypatch.setattr('sys.argv',['evaluate','--live','--development-only','--receipt',str(receipt),'--output',str(output)])
 assert evaluate.main()==0
 report=json.loads(capsys.readouterr().out)
 assert report['checks']['curated']['failed_ids']==[data['cases'][0]['id']]
 assert report['checks']['negative']['failed_ids']==[data['cases'][-1]['id']]

def test_cli_preserves_partial_live_run_and_failed_case(tmp_path,monkeypatch,capsys):
 data=frozen();monkeypatch.setattr(evaluate,'load_cases',lambda _:data)
 monkeypatch.setattr(evaluate,'GroundedAnswer',Mock())
 def fail(service,selection,settings,checkpoint=None):
  checkpoint([],failed_case=selection['cases'][0]['id'],error_type='RuntimeError')
  raise RuntimeError('synthetic')
 monkeypatch.setattr(evaluate,'live_run',fail)
 receipt=tmp_path/'receipt.json';receipt.write_text('{}');output=tmp_path/'partial.json'
 monkeypatch.setattr('sys.argv',['evaluate','--live','--development-only','--receipt',str(receipt),'--output',str(output)])
 assert evaluate.main()==1
 artifact=json.loads(output.read_text())
 assert artifact['kind']=='live interrupted' and artifact['failed_case']==data['cases'][0]['id']

@pytest.mark.parametrize('kind,corrupt',[
 ('live curated only',False),('live development only',False),('live curated only',True)])
def test_cli_scores_live_subset_artifacts(tmp_path,monkeypatch,capsys,kind,corrupt):
 data=frozen();monkeypatch.setattr(evaluate,'load_cases',lambda _:data)
 selected={'curated'} if kind=='live curated only' else {'curated','negative'}
 subset=dict(data,cases=[case for case in data['cases'] if case['set'] in selected])
 rows=results(subset)
 if corrupt:rows.pop()
 artifact=tmp_path/'subset.json'
 artifact.write_text(json.dumps(dict(kind=kind,corpus_hash=data['corpus_hash'],results=rows)))
 monkeypatch.setattr('sys.argv',['evaluate','--results',str(artifact)])
 if corrupt:
  assert evaluate.main()==1
  assert capsys.readouterr().out.startswith('Evaluation failed;')
 else:
  assert evaluate.main()==0
  report=json.loads(capsys.readouterr().out)
  assert report['metrics']['curated']['total']==20
  assert ('negative' in report['metrics']) == (kind=='live development only')

def test_cli_rejects_result_for_other_heldout_set(tmp_path,monkeypatch,capsys):
 data=frozen();monkeypatch.setattr(evaluate,'load_cases',lambda _:data)
 artifact=tmp_path/'other.json'
 artifact.write_text(json.dumps(dict(kind='synthetic',corpus_hash=data['corpus_hash'],heldout_set_id='other',results=results(data))))
 monkeypatch.setattr('sys.argv',['evaluate','--results',str(artifact)])
 assert evaluate.main()==1
 assert capsys.readouterr().out.startswith('Evaluation failed;')
