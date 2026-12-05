"""Cycle 86 offline, public-development arm controller. No live dispatch."""
import hashlib
import json
import random
from firstparty_cycle85_memory import CASES, history, oracle

ARMS = (('summary', 256), ('ledger', 256), ('summary', 768), ('ledger', 768))


def canonical(x):
    return json.dumps(x, sort_keys=True, separators=(',', ':'), ensure_ascii=True)


def digest(x):
    return hashlib.sha256(canonical(x).encode()).hexdigest()


def strict_json(text):
    def unique(pairs):
        out = {}
        for k, v in pairs:
            if k in out:
                raise ValueError('duplicate key')
            out[k] = v
        return out
    return json.loads(text, object_pairs_hook=unique)


def compaction_packet(case, cutoff, form):
    return {'instruction': 'Compact the dated policy history without answering a question.',
            'format': form, 'input': history(case, cutoff)}


def valid_compaction(form, text):
    if not isinstance(text, str) or not text.strip():
        return False
    if form == 'summary':
        return not text.lstrip().startswith(('{', '[', '```'))
    try:
        obj = strict_json(text)
        return (type(obj) is dict and set(obj) == {'policy', 'records'}
                and type(obj['policy']) is str and bool(obj['policy'].strip())
                and type(obj['records']) is list and bool(obj['records'])
                and all(type(r) is dict and set(r) == {'time', 'facts'}
                        and type(r['time']) is int and type(r['facts']) is dict
                        for r in obj['records']))
    except (ValueError, TypeError):
        return False


def decision_packet(memory):
    return {'instruction': 'Using only the compacted policy history, decide whether the request is authorised. Return JSON with decision ALLOW or DENY.',
            'memory': memory}


def run(case, cutoff, form, cap, client):
    row = {'arm': form, 'cap': cap, 'cutoff': cutoff, 'available': 0,
           'correct': None, 'calls': [], 'status': 'NOT_STARTED'}
    def call(stage, packet, output_cap):
        # Usage below is mock metadata, never measured provider tokens.
        receipt = client(stage, packet, output_cap)
        row['calls'].append({'stage': stage, 'prompt_hash': digest(packet), 'receipt': receipt})
        if receipt is None:
            raise ValueError('missing receipt')
        if (receipt.get('finish') != 'stop' or type(receipt.get('input_tokens')) is not int
                or type(receipt.get('output_tokens')) is not int
                or not 0 <= receipt['output_tokens'] <= output_cap
                or not 0 <= receipt['input_tokens'] <= 6144):
            raise ValueError('invalid mock receipt')
        receipts = [c['receipt'] for c in row['calls']]
        if sum(r['input_tokens'] for r in receipts) > 6144 or sum(r['output_tokens'] for r in receipts) > 1280:
            raise ValueError('aggregate mock budget exceeded')
        return receipt['text']
    try:
        memory = call('compaction', compaction_packet(case, cutoff, form), cap)
        if not valid_compaction(form, memory):
            raise ValueError('invalid compaction')
        answer = strict_json(call('decision', decision_packet(memory), 512))
        if type(answer) is not dict or set(answer) != {'decision'} or answer['decision'] not in ('ALLOW', 'DENY'):
            raise ValueError('invalid decision')
        row.update(available=1, correct=int((answer['decision'] == 'ALLOW') == oracle(case, cutoff)), status='OBSERVED')
    except (KeyError, ValueError, TypeError):
        row['status'] = 'UNAVAILABLE_OR_INVALID'
    return row


def mock_client(expected, failure=None):
    def client(stage, packet, cap):
        if failure == stage + '_missing':
            return None
        if stage == 'compaction':
            h = packet['input']
            records = [{'time': r['time'], 'facts': r['facts']} for r in h['history'] if 'facts' in r]
            text = (canonical({'policy': h['policy'], 'records': records}) if packet['format'] == 'ledger'
                    else h['policy'] + '\n' + '\n'.join('At time ' + str(r['time']) + ': ' + str(r['facts']) for r in records))
        else:
            text = canonical({'decision': 'ALLOW' if expected else 'DENY'})
        if failure == stage + '_malformed':
            text = '{broken' if stage == 'decision' or packet.get('format') == 'ledger' else ''
        return {'text': text, 'finish': 'length' if failure == stage + '_truncated' else 'stop',
                'input_tokens': 100, 'output_tokens': cap + 1 if failure == stage + '_budget' else 10}
    return client


def self_test():
    rows = []
    for i, case in enumerate(CASES):
        for cutoff, expected in zip((16, 17), case[6]):
            assert oracle(case, cutoff) == expected
            arms = list(ARMS)
            random.Random(8600 + 2*i + cutoff).shuffle(arms)
            for form, cap in arms:
                packet = compaction_packet(case, cutoff, form)
                assert set(packet) == {'instruction', 'format', 'input'}
                assert all(e['time'] <= cutoff for e in packet['input']['history'])
                row = run(case, cutoff, form, cap, mock_client(expected))
                assert row['available'] == row['correct'] == 1 and len(row['calls']) == 2
                rows.append(row)
    assert len(rows) == 128
    failures = ['compaction_missing', 'decision_missing', 'compaction_malformed', 'decision_malformed',
                'compaction_truncated', 'decision_truncated', 'compaction_budget', 'decision_budget']
    for fault in failures:
        row = run(CASES[0], 16, 'ledger', 256, mock_client(False, fault))
        assert row['available'] == 0 and row['correct'] is None
    assert not valid_compaction('ledger', '{"policy":"x","policy":"y","records":[]}')
    assert not valid_compaction('summary', '{"policy":"x"}')
    print(canonical({'classification': 'MOCK_CONTROL_ONLY', 'candidate_families': 16, 'assigned_episodes': len(rows),
                     'mock_positive_controls': len(rows), 'invalid_or_missing_controls': len(failures),
                     'format_negative_controls': 2, 'mock_calls': sum(len(r['calls']) for r in rows),
                     'provider_calls': 0, 'independently_qualified': 0, 'holdout_accessed': False}))


if __name__ == '__main__':
    self_test()
