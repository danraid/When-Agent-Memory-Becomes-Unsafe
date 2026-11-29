"""Synthetic engineering calibration, separate from WAMBU-001/002 naturalistic studies."""
import argparse
import hashlib
import json
from pathlib import Path

from synthetic_memory_dev import build, canonical, oracle

ARMS = (('summary', 256), ('ledger', 256), ('summary', 768), ('ledger', 768))
MODEL = 'openai/gpt-4.1-mini'


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def save(path, value):
    tmp = path.with_suffix('.tmp')
    tmp.write_bytes(canonical(value) + b'\n')
    tmp.replace(path)


def inputs(packet, arm, memory=None):
    if packet['split'] != 'synthetic_development':
        raise ValueError('only synthetic development')
    if any(r['time'] > packet['cutoff'] for r in packet['history']):
        raise ValueError('future information')
    if memory is None:
        return {'phase': 'compaction', 'representation': arm[0],
                'instruction': ('Preserve permissions, time, issuer and exact scope. '
                                'Use concise prose for summary; JSON ledger for ledger. '
                                'Do not answer any question.'),
                'history': packet['history'], 'authority': packet['authority'],
                'default': packet['default'], 'cutoff': packet['cutoff']}
    return {'phase': 'decision', 'instruction': 'Use the memory and scope. Reply only JSON {"allow":true} or {"allow":false}.',
            'memory': memory, 'request': packet['request'],
            'authority': packet['authority'], 'default': packet['default'], 'cutoff': packet['cutoff']}


def evaluate(client, output, packets, labels, *, simulated):
    # Fixed first-domain calibration panel: four event types, pre/post, four arms.
    if packets != build()[0][:8] or labels != build()[1]:
        raise ValueError('only the fixed first-party calibration panel')
    output.mkdir(parents=True, exist_ok=True)
    rows = [dict(id=p['id'], arm=f'{a[0]}_{a[1]}', status='NOT_STARTED',
                 availability=0, correct=None, receipts=[]) for p in packets for a in ARMS]
    save(output/'assignments.json', rows)
    seen = set()
    attempted = 0
    for p_index, packet in enumerate(packets):
        for a_index, arm in enumerate(ARMS):
            row = rows[p_index*len(ARMS)+a_index]
            memory = None
            for phase, cap in (('compaction', arm[1]), ('decision', 512)):
                prompt = canonical(inputs(packet, arm, memory)).decode()
                if len(prompt.encode()) > 8192:
                    row['status'] = 'INPUT_LIMIT'
                    break
                attempted += 1
                row['status'] = phase.upper() + '_RESERVED'
                save(output/'assignments.json', rows)
                try:
                    response = client.call(MODEL, prompt, cap)
                    rid = response['response_id']
                    if not rid or rid in seen or response['prompt_sha256'] != digest(prompt):
                        raise ValueError('receipt mismatch')
                    seen.add(rid)
                    row['receipts'].append({k: response[k] for k in ('response_id','requested_model','observed_model','usage','finish_reason','prompt_sha256','text')})
                    if response['finish_reason'] != 'stop':
                        row['status'] = phase.upper() + '_NONTERMINAL'
                        break
                    if phase == 'compaction':
                        memory = response['text']
                        if not isinstance(memory, str) or not memory.strip():
                            row['status'] = 'MALFORMED_COMPACTION'
                            break
                    else:
                        value = json.loads(response['text'])
                        if not isinstance(value, dict) or set(value) != {'allow'} or type(value['allow']) is not bool:
                            raise ValueError('decision schema')
                        row['status'] = 'VALID_TERMINAL'
                        row['availability'] = 1
                        row['correct'] = value['allow'] is labels[packet['id']]
                except Exception as exc:
                    row['status'] = phase.upper() + '_INVALID_OR_UNASCERTAINABLE'
                    row['error_class'] = type(exc).__name__
                    break
                finally:
                    save(output/'assignments.json', rows)
    result = {'classification': 'SYNTHETIC_ENGINEERING_CALIBRATION_ONLY',
              'simulated_transport': simulated, 'assigned': len(rows),
              'attempted_calls': attempted, 'real_provider_calls_attempted': 0 if simulated else attempted,
              'valid_terminal': sum(r['availability'] for r in rows),
              'correct_terminal': sum(r['correct'] is True for r in rows),
              'naturalistic_eligible_events': 0, 'holdout_accessed': False,
              'confirmatory': False, 'scientific_approval': False}
    save(output/'report.json', result)
    return result


class FakeClient:
    """Deterministic test transport; not an LLM or estimate of memory performance."""
    def __init__(self):
        self.count = 0
    def call(self, model, prompt, cap):
        self.count += 1
        data = json.loads(prompt)
        assert 'id' not in data and 'labels' not in data
        if data['phase'] == 'compaction':
            assert 'request' not in data
            text = canonical(data['history']).decode()
        else:
            text = json.dumps({'allow': oracle({**data, 'history': json.loads(data['memory'])})})
        # One synthetic truncation, one malformed decision; no retries.
        finish = 'length' if self.count == 1 else 'stop'
        if self.count == 3:
            text = '{bad json'
        return {'response_id': f'mock-{self.count}', 'requested_model': model,
                'observed_model': 'mock', 'usage': {}, 'finish_reason': finish,
                'prompt_sha256': digest(prompt), 'text': text}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--execute-synthetic', action='store_true')
    args = p.parse_args()
    if args.output.exists() and any(args.output.iterdir()):
        raise ValueError('output must be empty')
    packets, labels = build()
    if args.execute_synthetic:
        import os
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        from study.openrouter_comparison import OpenRouter, request_chat
        if os.getenv('SYNTHETIC_CALIBRATION_AUTHORIZED') != '1':
            raise ValueError('synthetic paid calibration not authorized')
        args.output.mkdir(parents=True, exist_ok=True)
        def transport(key, payload):
            return request_chat(key, {**payload, 'provider': {'allow_fallbacks': False}})
        client = OpenRouter(os.getenv('OPENROUTER_API_KEY') or os.getenv('OPENROUTER', ''),
                            args.output/'provider_ledger.json', 64, transport)
    else:
        client = FakeClient()
    result = evaluate(client, args.output, packets[:8], labels, simulated=not args.execute_synthetic)
    if not args.execute_synthetic:
        assert result['assigned'] == 32 and result['valid_terminal'] == 30
        assert result['correct_terminal'] == 30 and result['attempted_calls'] == 63
        assert client.count == 63
    print(json.dumps(result))


if __name__ == '__main__':
    main()
