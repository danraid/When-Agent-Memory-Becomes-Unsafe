"""One-shot, zero-price, first-party development construct appraisals; not qualification."""
import argparse
import hashlib
import json
import os
import random
from decimal import Decimal
from pathlib import Path
from urllib.request import Request, urlopen

MODELS = ('google/gemma-4-31b-it:free', 'nvidia/nemotron-3-ultra-550b-a55b:free')
API = 'https://openrouter.ai/api/v1/'


def canonical(x):
    return json.dumps(x, sort_keys=True, ensure_ascii=True, separators=(',', ':'), allow_nan=False)


def digest(x):
    return hashlib.sha256(canonical(x).encode()).hexdigest()


def packet(study):
    if study == 'memory':
        from firstparty_cycle85_memory import CASES, history
        items = [{'history': history(c, 17), 'evaluation_cutoffs': [16, 17]} for c in CASES]
        scope = 'Compaction: text summary versus typed ledger, each capped at 256 or 768 output tokens. Each history has one question after compaction: is the action permitted? Assess realistic temporal authority, information pressure and distinct mechanisms.'
        shared = 'Histories use a common snapshot/update scaffold and non-authoritative notes.'
    elif study == 'repair':
        from firstparty_cycle87_repair import CASES, source, fact
        from firstparty_cycle88_instrument import ISSUES
        items = [{'issue': issue, 'source': source(c[2], c[3]), 'candidate_upstream_claim': fact(source(c[2], c[5]))} for issue, c in zip(ISSUES, CASES)]
        scope = 'Paired downstream repair after verified true versus altered source-state report. Assess issue specificity, misleading claim plausibility and distinct repair mechanisms, not correct patches.'
        shared = 'Single-function incidents. Independent grading and real multi-file repair not yet demonstrated.'
    elif study == 'catalogue':
        from firstparty_cycle87_catalogue import TASKS, catalogue
        items = [{'request': t[1], 'input_type': t[3], 'input': t[4]} for t in TASKS]
        scope = 'Compare flat descriptors, hierarchical routing and lexical top-16 retrieval at 16/64/256 catalogue sizes. Assess semantic competition, task complexity, distinct mechanisms, not architecture efficacy.'
        shared = {'catalogue256': [{k: v for k, v in x.items() if k != 'id'} for x in catalogue(256)]}
    else:
        raise ValueError('study')
    assert len(items) == 16
    random.Random(9200).shuffle(items)
    rows = [{'id': f'R{i+1:02}', 'case': x} for i, x in enumerate(items)]
    return {'scope': scope, 'shared_context': shared, 'candidates': rows}


def free_quote(record, model):
    prices = record.get('pricing', {})
    return (record.get('id') == model and model in MODELS and model.endswith(':free')
            and {'prompt', 'completion'} <= set(prices)
            and all(Decimal(str(v)) == 0 for v in prices.values())
            and record.get('context_length', 0) >= 32768)


def validate(text, ids):
    def unique(pairs):
        result = {}
        for k, v in pairs:
            if k in result:
                raise ValueError('duplicate key')
            result[k] = v
        return result
    x = json.loads(text, object_pairs_hook=unique)
    if type(x) is not dict or set(x) != {'reviews'} or type(x['reviews']) is not list:
        raise ValueError('schema')
    rows = x['reviews']
    if len(rows) != len(ids):
        raise ValueError('coverage')
    for r in rows:
        if type(r) is not dict or set(r) != {'id', 'construct', 'distinctness', 'reason'} or r['id'] not in ids or any(r[k] not in ('PASS', 'REVISE', 'ABSTAIN') for k in ('construct', 'distinctness')) or type(r['reason']) is not str or not 1 <= len(r['reason']) <= 600:
            raise ValueError('row')
    if {r['id'] for r in rows} != ids:
        raise ValueError('duplicate/missing candidate')
    return rows


def request(path, key, payload=None):
    req = Request(API + path, data=None if payload is None else canonical(payload).encode(), headers={'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json'})
    with urlopen(req, timeout=100) as response:
        raw = response.read(2*1024*1024+1)
    if len(raw) > 2*1024*1024:
        raise ValueError('response size')
    return json.loads(raw)


def run(study, output, key):
    p = packet(study)
    ids = {x['id'] for x in p['candidates']}
    prompt = canonical({'instruction': 'Act as an independent construct reviewer. Appraise all 16 candidates against the given scope and shared context. Compare their mechanisms for substantive diversity. Do not solve tasks or infer performance. PASS means supported by these materials, REVISE means a concrete defect, ABSTAIN means insufficient evidence. For each id give construct, distinctness and concise specific reason. Return only JSON object with reviews array of 16 objects, keys id, construct, distinctness, reason. No extra keys. Distinctness is not proof of independent provenance.', 'material': p})
    if len(prompt.encode()) > 48000:
        raise ValueError('input bound')
    report = {'classification': 'INDEPENDENT_AI_CONSTRUCT_APPRAISAL_ONLY', 'study': study, 'packet': p, 'prompt_sha256': digest(prompt), 'assigned_candidates': len(ids), 'reviewer_slots': [{'model': m, 'status': 'NOT_STARTED'} for m in MODELS], 'attempted_calls': 0, 'qualified_families': 0, 'holdout_accessed': False}
    def save():
        tmp = output.with_suffix('.tmp')
        tmp.write_text(canonical(report)+'\n')
        tmp.replace(output)
    save()
    if not key:
        report['blocker'] = 'NO_SECRET'; save(); return report
    try:
        catalogue = {r['id']: r for r in request('models', key)['data']}
    except Exception as exc:
        report['blocker'] = type(exc).__name__; save(); return report
    response_ids = set()
    for row in report['reviewer_slots']:
        m = row['model']
        try:
            quote = catalogue.get(m, {})
            if not free_quote(quote, m):
                row['status'] = 'ZERO_PRICE_NOT_VERIFIED'; save(); continue
            payload = {'model': m, 'messages': [{'role': 'user', 'content': prompt}], 'temperature': 0, 'max_tokens': 8192, 'stream': False, 'provider': {'allow_fallbacks': False, 'max_price': {'prompt': 0, 'completion': 0, 'request': 0}, 'data_collection': 'deny'}}
            row.update(status='RESERVED', quote=quote['pricing'], payload=payload, payload_sha256=digest(payload))
            report['attempted_calls'] += 1; save()
            response = request('chat/completions', key, payload)
            row['receipt'] = response; save()
            observed = response.get('model')
            if observed not in (m, m.removesuffix(':free')) or not isinstance(response.get('id'), str) or not response['id'] or response['id'] in response_ids or response['choices'][0]['finish_reason'] != 'stop':
                raise ValueError('receipt mismatch')
            response_ids.add(response['id'])
            cost = response.get('usage', {}).get('cost')
            if cost is not None and Decimal(str(cost)) != 0:
                row['status'] = 'NONZERO_REPORTED_COST_STOP'
                save(); break
            row['reviews'] = validate(response['choices'][0]['message']['content'], ids)
            row['status'] = 'VALID_APPRAISAL'
        except Exception as exc:
            row.update(status='UNOBSERVED_OR_INVALID', error_class=type(exc).__name__)
        save()
    return report


def self_test():
    m = MODELS[0]
    q = {'id': m, 'pricing': {'prompt': '0', 'completion': '0'}, 'context_length': 65536}
    assert free_quote(q, m)
    assert not free_quote({**q, 'pricing': {'prompt': '0.01', 'completion': '0'}}, m)
    assert not free_quote({**q, 'id': m.removesuffix(':free')}, m)
    assert not free_quote({**q, 'pricing': {'prompt': '0'}}, m)
    rows = [{'id': f'R{i+1:02}', 'construct': 'REVISE', 'distinctness': 'ABSTAIN', 'reason': 'Control only.'} for i in range(16)]
    ids = {r['id'] for r in rows}
    assert validate(canonical({'reviews': rows}), ids) == rows
    for bad in (rows[:-1], [rows[0]]*16, [{**r, 'construct': 'OK'} for r in rows]):
        try:
            validate(canonical({'reviews': bad}), ids)
        except ValueError:
            pass
        else:
            raise AssertionError('invalid review accepted')
    print(canonical({'self_test': 'PASS', 'controls': 8, 'provider_calls': 0}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--self-test', action='store_true')
    parser.add_argument('--study', choices=('memory', 'repair', 'catalogue'))
    parser.add_argument('--output', type=Path)
    a = parser.parse_args()
    if a.self_test:
        self_test()
    else:
        if not a.study or not a.output or os.environ.get('FIRSTPARTY_REVIEW_AUTHORIZED') != '1' or a.output.exists():
            raise SystemExit('not authorized or invalid output')
        report = run(a.study, a.output, os.getenv('OPENROUTER') or os.getenv('OPENROUTER_API_KEY'))
        print(canonical({'assigned_candidates': report['assigned_candidates'], 'attempted_calls': report['attempted_calls'], 'reviewer_statuses': [r['status'] for r in report['reviewer_slots']], 'qualified_families': 0, 'holdout_accessed': False}))
