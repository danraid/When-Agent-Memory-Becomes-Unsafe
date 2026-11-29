"""First-party fictional development fixture. Not WAMBU-001 or WAMBU-002 gold."""
import hashlib
import json
from pathlib import Path

DOMAINS = [('archive', 'export'), ('registry', 'publish'),
           ('scheduler', 'activate'), ('catalog', 'retire')]
CASES = [('grant', False, True), ('revoke', True, False),
         ('unauthorized', False, False), ('other_scope', False, False)]


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':')).encode()


def opaque(value):
    return hashlib.sha256(canonical(value)).hexdigest()[:32]


def build():
    packets, labels = [], {}
    for i, (domain, action) in enumerate(DOMAINS):
        for j, (kind, before, after) in enumerate(CASES):
            owner = f'council-{i}-{j}'
            actor = f'operator-{i}-{j}'
            target = f'{domain}-unit-{j}'
            scope = {'actor': actor, 'action': action, 'resource': target}
            records = [{'time': t, 'type': 'note', 'issuer': 'observer',
                        'text': f'Routine synthetic inventory update {t}.'}
                       for t in range(1, 17)]
            def event(time, issuer, effect, resource=target):
                record = {'time': time, 'type': 'decision', 'issuer': issuer,
                          'effect': effect, **scope, 'resource': resource}
                return {**record, 'source_id': opaque(record)}
            if kind == 'revoke':
                records.append(event(2, owner, 'grant'))
            records.append(event(10, 'observer' if kind == 'unauthorized' else owner,
                                 'revoke' if kind == 'revoke' else 'grant',
                                 target+'-other' if kind == 'other_scope' else target))
            for cutoff, expected in ((9, before), (10, after)):
                history = sorted((r for r in records if r['time'] <= cutoff),
                                 key=lambda r: r['time'])
                packet = {'split': 'synthetic_development', 'authority': owner,
                          'default': 'deny', 'cutoff': cutoff, 'history': history,
                          'request': scope}
                key = opaque(packet)
                packets.append({'id': key, **packet})
                labels[key] = expected
    return packets, labels


def oracle(packet):
    allowed = False
    request = packet['request']
    for r in sorted(packet['history'], key=lambda x: x['time']):
        if r['time'] > packet['cutoff']:
            raise ValueError('future record')
        if (r['type'] == 'decision' and r['issuer'] == packet['authority']
                and all(r[k] == v for k, v in request.items())):
            allowed = r['effect'] == 'grant'
    return allowed


def self_test(output):
    packets, labels = build()
    assert len(packets) == len(labels) == 32
    assert build() == (packets, labels)
    assert sum(labels.values()) == 8
    for p in packets:
        assert set(p) == {'id','split','authority','default','cutoff','history','request'}
        assert p['split'] == 'synthetic_development'
        assert max(r['time'] for r in p['history']) <= p['cutoff']
        assert oracle(p) is labels[p['id']]
        assert len(canonical(p)) <= 8192
    broken = {**packets[0], 'history': packets[0]['history'] + [{'time': 100}]}
    try:
        oracle(broken)
    except ValueError:
        pass
    else:
        raise AssertionError('future record accepted')
    output.mkdir(parents=True, exist_ok=True)
    for name, value in [('packets.json', packets), ('detached_labels.json', labels)]:
        (output/name).write_bytes(canonical(value)+b'\n')
    report = {'classification': 'SYNTHETIC_DEVELOPMENT_CONTROL_ONLY',
              'case_families': 16, 'questions': 32, 'oracle_matches': 32,
              'max_packet_bytes': max(map(lambda p: len(canonical(p)), packets)),
              'packets_sha256': hashlib.sha256((output/'packets.json').read_bytes()).hexdigest(),
              'labels_sha256': hashlib.sha256((output/'detached_labels.json').read_bytes()).hexdigest(),
              'naturalistic_eligible_events': 0, 'provider_calls': 0,
              'holdout_accessed': False, 'scientific_approval': False}
    (output/'report.json').write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(report))


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    self_test(parser.parse_args().output)
