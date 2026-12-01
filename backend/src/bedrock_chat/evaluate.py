"""Frozen corpus evaluation; live calls require an explicit --live invocation."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import random
import re
import time

from .corpus import CorpusError, approved_corpus, chunks
from .embeddings import create_embeddings, embed
from .ingest import atomic_json
from .rag import ABSTENTION, GroundedAnswer
from .search import retrieve


def eligible_chunks(documents):
    # Sampling provenance stays bound to the original chunker; questions never resample.
    kinds = {entry['id']: entry['kind'] for entry, _ in documents}
    return [row for row in chunks(documents, version=1) if len(re.findall(r'\w+', row['content'])) >= 35
            and row['location'].lower() not in {'next steps', 'see also'}
            and not (kinds[row['document_id']] == 'microsoft-learn' and 'historical August' in row['location'])]


def load_cases(root):
    documents, fingerprint = approved_corpus(root)
    data = json.loads((root / 'documents/evaluation/cases.json').read_text(encoding='utf-8'))
    cases = data.get('cases', [])
    counts = Counter(case.get('set') for case in cases)
    population = eligible_chunks(documents)
    sampling = data['sampling']
    historical_population = sampling.get('eligible_population', [])
    historical_selected = (random.Random(sampling.get('seed')).sample(historical_population, counts['curated'])
                           if len(historical_population) >= counts['curated'] else [])
    historical_hash = hashlib.sha256(json.dumps(
        historical_population, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    if (data.get('version') != 1 or data.get('corpus_hash') != fingerprint
            or not re.fullmatch(r'[a-f0-9]{64}', data.get('sampling_corpus_hash', ''))
            or not 1 <= counts['curated'] <= 34 or counts['heldout'] != 20 or counts['negative'] != 10
            or len(cases) != sum(counts[name] for name in ('curated', 'heldout', 'negative'))
            or len({case['id'] for case in cases}) != len(cases)
            or len(set(historical_population)) != len(historical_population)
            or sampling.get('eligible_population_sha256') != historical_hash
            or sampling.get('selected') != historical_selected
            or (data.get('sampling_corpus_hash') == fingerprint
                and historical_population != [row['id'] for row in population])):
        raise CorpusError('Evaluation corpus, counts or frozen sampling changed')
    if [case.get('sampled_chunk_id') for case in cases if case['set'] == 'curated'] != sampling['selected']:
        raise CorpusError('Curated questions differ from frozen random selection')
    indexed = chunks(documents)
    for case in (case for case in cases if case['set'] != 'heldout'):
        if (not isinstance(case['question'], str) or not case['question'].strip() or len(case['question']) > 4000
                or (case['set'] == 'negative') != (case['expected'] == [])):
            raise CorpusError('Invalid evaluation question or expected evidence')
        for expected in case['expected']:
            if not expected['quote'] or not any(matches(row, expected) for row in indexed):
                raise CorpusError('Expected supporting passage is absent')
    if (Counter(case['category'] for case in cases if case['set'] == 'heldout') != {'application': 10, 'microsoft-learn': 10}
            or Counter(case['category'] for case in cases if case['set'] == 'negative') != {'application': 5, 'microsoft-learn': 5}):
        raise CorpusError('Evaluation source-family counts changed')
    return data


def matches(row, expected):
    return (row['document_id'] == expected['document_id'] and row['location'] == expected['location']
            and expected['quote'] in row['content'])


def answer_hash(answer):
    return hashlib.sha256(json.dumps(answer, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def use_heldout_file(root, data, path):
    frozen = json.loads(path.read_text(encoding='utf-8'))
    cases = frozen.get('cases', [])
    sampling = frozen.get('sampling', {})
    documents, fingerprint = approved_corpus(root)
    kinds = {entry['id']: entry['kind'] for entry, _ in documents}
    base_cases = data['cases']
    development = [case for case in base_cases if case['set'] in {'curated', 'negative'}]
    previous = [case for case in base_cases if case['set'] == 'heldout']
    excluded_locations = {
        ('app-rag', 'How answers are generated'),
        ('app-readme', 'Personal Azure chat'),
        ('app-costs', 'Budget and release gate'),
        ('app-auth', 'Historical migration verification and remaining work'),
        ('app-auth', 'Runtime inputs'),
        ('app-auth', 'Backend Entra token contract'),
        ('app-infrastructure', 'Application Terraform resources'),
        ('app-web', 'Same-origin Flask shell and privacy headers'),
    }
    chunks_by_id = {row['id']: row for row in eligible_chunks(documents)}
    extra_chunk_ids = sampling.get('excluded_chunk_ids', [])
    exclusion_reason = sampling.get('excluded_chunk_ids_reason', '')
    if (not isinstance(extra_chunk_ids, list) or any(not isinstance(ident, str) for ident in extra_chunk_ids)
            or len(set(extra_chunk_ids)) != len(extra_chunk_ids)
            or not set(extra_chunk_ids) <= set(chunks_by_id)
            or (extra_chunk_ids and exclusion_reason != 'chunks selected by prior exposed held-out sets')):
        raise CorpusError('Invalid prior held-out attempt exclusions')
    excluded_chunk_ids = set(extra_chunk_ids)
    support_chunk_ids = {ident for ident, row in chunks_by_id.items()
                         if any(matches(row, expected) for case in base_cases for expected in case['expected'])}
    populations = {
        family: [row['id'] for row in chunks_by_id.values()
                 if kinds[row['document_id']] == family
                 and row['id'] not in excluded_chunk_ids
                 and row['id'] not in support_chunk_ids
                 and (row['document_id'], row['location']) not in excluded_locations
                 and not (family == 'application' and row['document_id'] == 'app-readme'
                          and row['location'] == 'Offline checks')]
        for family in ('application', 'microsoft-learn')
    }
    rng = random.Random(sampling.get('seed'))
    expected_sample = {family: [row['id'] for row in rng.sample(
        [chunks_by_id[ident] for ident in populations[family]], 10)]
        for family in ('application', 'microsoft-learn')}
    expected_exclusions = [
        'exact passages supporting the frozen curated and original held-out cases',
        'app-rag / How answers are generated (previous live demonstration question)',
        'sections containing superseded deployment/configuration details in app-readme, app-costs, app-auth, app-infrastructure and app-web',
        'app-readme / Offline checks (legacy Pipenv instructions do not match current uv packaging)',
    ]
    if extra_chunk_ids:
        expected_exclusions.append(exclusion_reason)
    if (frozen.get('format_version') != 1 or not frozen.get('set_id')
            or frozen.get('corpus_hash') != fingerprint
            or frozen.get('development_cases_sha256') != hashlib.sha256(
                json.dumps(development, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
            or frozen.get('previous_heldout_cases_sha256') != hashlib.sha256(
                json.dumps(previous, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
            or frozen.get('cases_sha256') != hashlib.sha256(
                json.dumps(cases, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
            or sampling.get('method') != 'one random.Random(seed); sample 10 eligible passages per family, application then Microsoft Learn'
            or sampling.get('exclusions') != expected_exclusions
            or sampling.get('excluded_chunk_ids_sha256') != hashlib.sha256(
                json.dumps(extra_chunk_ids, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
            or sampling.get('eligible_population_count') != {key: len(value) for key, value in populations.items()}
            or sampling.get('eligible_population_sha256') != {
                key: hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
                for key, value in populations.items()}
            or sampling.get('selected_chunk_ids') != expected_sample
            or len(cases) != 20 or [case.get('id') for case in cases] != [f'heldout-v3-{n:02d}' for n in range(1, 21)]
            or Counter(case.get('category') for case in cases) != {'application': 10, 'microsoft-learn': 10}
            or len({case['question'].strip().casefold() for case in cases
                    if isinstance(case.get('question'), str)}) != 20):
        raise CorpusError('Fresh held-out set is not the frozen, balanced corpus sample')
    sampled_ids = {family: set(identifiers) for family, identifiers in expected_sample.items()}
    for case in cases:
        expected = case.get('expected', [])
        chunk_id = case.get('sampled_chunk_id')
        question = case.get('question')
        if (case.get('set') != 'heldout' or not isinstance(question, str)
                or not question.strip() or len(question) > 4000 or len(expected) != 1
                or chunk_id not in chunks_by_id
                or chunk_id not in sampled_ids.get(case.get('category'), set())
                or expected[0].get('document_id') != chunks_by_id[chunk_id]['document_id']
                or expected[0].get('location') != chunks_by_id[chunk_id]['location']
                or not matches(chunks_by_id[chunk_id], expected[0])
                or (expected[0]['document_id'], expected[0]['location']) in excluded_locations):
            raise CorpusError('Fresh held-out question or supporting passage is invalid')
    development_questions = {case['question'].strip().casefold() for case in development}
    if any(case['question'].strip().casefold() in development_questions for case in cases):
        raise CorpusError('Fresh held-out questions overlap development questions')
    return dict(data, cases=[case for case in base_cases if case['set'] != 'heldout'] + cases,
                heldout_set_id=frozen['set_id'])


def summary(data, results, reviews):
    if len(results) != len(data['cases']) or {r['id'] for r in results} != {c['id'] for c in data['cases']}:
        raise CorpusError('Evaluation results are missing or duplicated')
    by_id = {row['id']: row for row in results}
    review_ids = {r['id']: r for r in reviews}
    totals, passed = Counter(), Counter()
    pending, unsupported, positive_abstentions = [], [], []
    for case in data['cases']:
        result = by_id[case['id']]
        totals[case['set']] += 1
        answer = result['answer']
        abstained = answer['text'] == ABSTENTION and answer['sources'] == []
        success = (abstained if case['set'] == 'negative' else
                   any(matches(row, expected) for row in result['retrieved'][:4] for expected in case['expected']))
        passed[case['set']] += int(success)
        if abstained and case['set'] != 'negative':
            positive_abstentions.append(case['id'])
        if not abstained:
            review = review_ids.get(case['id'])
            if review is None or review.get('answer_hash') != answer_hash(answer):
                pending.append(case['id'])
            elif review.get('all_substantive_claims_supported') is not True or not answer['sources']:
                unsupported.append(case['id'])
    metrics = {name: dict(passed=passed[name], total=totals[name], rate=passed[name] / totals[name])
               for name in totals}
    accepted = (set(totals) == {'curated', 'heldout', 'negative'}
                and passed['curated'] == totals['curated'] and passed['heldout'] >= 18
                and passed['negative'] == 10 and not pending and not unsupported)
    return dict(metrics=metrics, claim_reviews_pending=pending, unsupported_claim_cases=unsupported,
                positive_abstentions=positive_abstentions, quality_targets_met=accepted)


def live_run(service, data, settings, checkpoint=None):
    if settings.get('AZURE_AUTH_MODE') != 'azure_cli':
        raise CorpusError('Evaluation requires explicit developer CLI credentials')
    client = create_embeddings(settings)
    results = []
    for case in data['cases']:
        started = time.monotonic()
        try:
            service.ready()
            vectors, tokens = embed(client, settings, [case['question']])
            evidence = retrieve(service.search, settings, vectors[0], case['question'])
            answer = service.answer_from_retrieval(case['question'], evidence, tokens)
            results.append(dict(id=case['id'], retrieved=evidence, answer=answer,
                                answer_hash=answer_hash(answer), retrieval_embedding_tokens=tokens,
                                elapsed_seconds=time.monotonic() - started))
        except Exception as error:
            if checkpoint is not None:
                checkpoint(results, failed_case=case['id'], error_type=type(error).__name__)
            raise
        if checkpoint is not None:
            checkpoint(results)
    return results


def main():
    parser = argparse.ArgumentParser(description='Inspect frozen cases or explicitly run billable live RAG evaluation')
    parser.add_argument('--root', type=Path, default=Path.cwd())
    parser.add_argument('--live', action='store_true')
    parser.add_argument('--curated-only', action='store_true', help='Calibrate without running held-out or negative cases')
    parser.add_argument('--development-only', action='store_true',
                        help='Run curated and negative cases without held-out questions')
    parser.add_argument('--receipt', type=Path, help='Explicit staged receipt for live evaluation')
    parser.add_argument('--heldout-file', type=Path, help='Explicit frozen replacement held-out set')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--results', type=Path, help='Score an existing private result artifact without cloud calls')
    parser.add_argument('--reviews', type=Path, help='Human claim-support review bound to each answer hash')
    args = parser.parse_args()
    try:
        data = load_cases(args.root)
        if args.heldout_file:
            if args.curated_only or args.development_only:
                raise CorpusError('A replacement held-out set is only valid for full evaluation')
            data = use_heldout_file(args.root, data, args.heldout_file)
        if args.curated_only and args.development_only:
            raise CorpusError('Choose one live evaluation subset')
        if (args.curated_only or args.development_only) and not args.live:
            raise CorpusError('Evaluation subsets require explicit live invocation')
        if args.receipt and not args.live:
            raise CorpusError('A staged receipt is only accepted for explicit live evaluation')
        if args.development_only and not args.receipt:
            raise CorpusError('Development evaluation requires an explicit staged receipt')
        if args.live and not (args.curated_only or args.development_only) and not args.heldout_file:
            raise CorpusError('Full live evaluation requires an explicit frozen held-out set')
        if args.live:
            if args.results or args.reviews or args.output is None or args.output.exists():
                raise CorpusError('Live evaluation needs a new output artifact')
            if args.curated_only or args.development_only:
                selected = {'curated'} if args.curated_only else {'curated', 'negative'}
                data = dict(data, cases=[case for case in data['cases'] if case['set'] in selected])
            receipt = json.loads(args.receipt.read_text(encoding='utf-8')) if args.receipt else None
            def checkpoint(rows, failed_case=None, error_type=None):
                atomic_json(args.output, dict(kind='live interrupted' if failed_case else 'live in progress',
                                              corpus_hash=data['corpus_hash'],
                                              heldout_set_id=data.get('heldout_set_id'), results=rows,
                                              failed_case=failed_case, error_type=error_type))

            results = live_run(GroundedAnswer(os.environ, args.root, receipt=receipt), data, os.environ,
                               checkpoint=checkpoint)
            kind = 'live development only' if args.development_only else 'live curated only' if args.curated_only else 'live'
            atomic_json(args.output, dict(kind=kind, corpus_hash=data['corpus_hash'],
                                          heldout_set_id=data.get('heldout_set_id'), results=results))
            if args.curated_only or args.development_only:
                by_set = {}
                for case, result in zip(data['cases'], results, strict=True):
                    abstained = result['answer']['text'] == ABSTENTION and result['answer']['sources'] == []
                    success = (abstained if case['set'] == 'negative' else
                               any(matches(row, expected) for row in result['retrieved'][:4]
                                   for expected in case['expected']))
                    metric = by_set.setdefault(case['set'], dict(passed=0, total=0, failed_ids=[]))
                    metric['total'] += 1
                    metric['passed'] += int(success)
                    if not success:
                        metric['failed_ids'].append(case['id'])
                reviews_required = [result['id'] for result in results
                                    if not (result['answer']['text'] == ABSTENTION and result['answer']['sources'] == [])]
                report = dict(kind=kind + '; claim-support review required', checks=by_set,
                              claim_reviews_required=reviews_required)
            else:
                report = summary(data, results, [])
                report['kind'] = 'live; claim-support review required'
        elif args.results:
            artifact = json.loads(args.results.read_text())
            if artifact['corpus_hash'] != data['corpus_hash']:
                raise CorpusError('Evaluation artifact corpus changed')
            if artifact.get('heldout_set_id') != data.get('heldout_set_id'):
                raise CorpusError('Evaluation artifact and frozen held-out set differ')
            if artifact.get('kind') in {'live development only', 'live curated only'}:
                selected = {'curated', 'negative'} if artifact['kind'] == 'live development only' else {'curated'}
                cases = [case for case in data['cases'] if case['set'] in selected]
                if {row['id'] for row in artifact['results']} != {case['id'] for case in cases}:
                    raise CorpusError('Evaluation artifact does not match its declared subset')
                data = dict(data, cases=cases)
            reviews = json.loads(args.reviews.read_text()) if args.reviews else []
            report = summary(data, artifact['results'], reviews)
            report['kind'] = artifact['kind']
        else:
            report = dict(kind='inspection only; no quality claim', corpus_hash=data['corpus_hash'],
                          heldout_set_id=data.get('heldout_set_id'),
                          cases=[dict(id=c['id'], set=c['set'], expected_sources=[e['document_id'] for e in c['expected']]) for c in data['cases']])
        report['live_acceptance'] = report.get('kind', '').startswith('live') and report.get('quality_targets_met', False)
        print(json.dumps(report, sort_keys=True))
        return 0
    except Exception:
        print('Evaluation failed; check frozen corpus, artifacts and explicit access. No automatic retry.')
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
