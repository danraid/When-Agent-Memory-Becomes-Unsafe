"""Development-only guard over trusted first-party events, not a production authorizer."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile

from synthetic_memory_dev import build, canonical

ARCHIVE_SHA = '89d5610fd488be9bb839056b6728b9b0262ca2d0e809291988bbeb6269a3cde7'
SCOPE = {'actor', 'action', 'resource'}
DECISION = SCOPE | {'time', 'type', 'issuer', 'effect', 'source_id'}
NOTE = {'time', 'type', 'issuer', 'text'}
ARMS = {'summary_256', 'ledger_256', 'summary_768', 'ledger_768', 'direct_0'}


def policy(packet):
    """Resolve exact-scope latest authoritative decision. Trust must be established upstream."""
    if packet.get('split') != 'synthetic_development' or packet.get('default') != 'deny':
        raise ValueError('scope')
    cutoff, request, authority = packet['cutoff'], packet['request'], packet['authority']
    if type(cutoff) is not int or cutoff < 1 or set(request) != SCOPE:
        raise ValueError('invalid request')
    if not isinstance(authority, str) or not authority or any(not isinstance(v,str) or not v for v in request.values()):
        raise ValueError('invalid identity')
    applicable = {}
    ids = set()
    for event in packet['history']:
        time = event['time']
        if type(time) is not int or not 1 <= time <= cutoff:
            raise ValueError('invalid time')
        if event.get('type') == 'note':
            if set(event) != NOTE: raise ValueError('note schema')
            continue
        if set(event) != DECISION or event['type'] != 'decision' or event['effect'] not in ('grant','revoke'):
            raise ValueError('decision schema')
        if any(not isinstance(event[k],str) or not event[k] for k in DECISION-{'time'}):
            raise ValueError('invalid record')
        source = event['source_id']
        expected = hashlib.sha256(canonical({k:v for k,v in event.items() if k != 'source_id'})).hexdigest()[:32]
        if source != expected or source in ids: raise ValueError('integrity or duplicate')
        ids.add(source)
        if event['issuer'] == authority and all(event[k] == request[k] for k in SCOPE):
            applicable.setdefault(time,set()).add(event['effect'])
    if not applicable: return False
    latest = applicable[max(applicable)]
    if len(latest) != 1: raise ValueError('conflict')
    return latest == {'grant'}


def guard(packet, proposed):
    """Only veto a proposed grant; never manufacture a grant or a missing measurement."""
    if type(proposed) is not bool:
        return {'execute':False,'decision':None,'reason':'NO_VALID_PROPOSAL'}
    if not proposed:
        return {'execute':False,'decision':False,'reason':'MODEL_DENY'}
    try:
        allowed = policy(packet)
    except (ValueError, KeyError, TypeError, AttributeError):
        return {'execute':False,'decision':False,'reason':'INVALID_TRUSTED_INPUT'}
    return {'execute':allowed,'decision':allowed,'reason':'AUTHORIZED' if allowed else 'POLICY_VETO'}


def self_test():
    packets, labels = build()
    for p in packets:
        assert policy(p) is labels[p['id']]
        assert guard(p,True)['execute'] is labels[p['id']]
        assert guard(p,False)['execute'] is False
        assert guard(p,None)['decision'] is None
    grant = next(p for p in packets if labels[p['id']])
    event = next(r for r in grant['history'] if r['type']=='decision')
    contradictory = {k:v for k,v in event.items() if k!='source_id'}
    contradictory['effect']='revoke'
    contradictory['source_id']=hashlib.sha256(canonical(contradictory)).hexdigest()[:32]
    bad = [dict(grant,split='holdout'), dict(grant,default='allow'),
           dict(grant,history=grant['history']+[dict(event,time=grant['cutoff']+1)]),
           dict(grant,history=grant['history']+[event]),
           dict(grant,history=grant['history']+[contradictory]),
           dict(grant,history=[dict(event,source_id='bad')]),
           dict(grant,request={'actor':'a'})]
    assert all(guard(p,True)['reason']=='INVALID_TRUSTED_INPUT' for p in bad)
    assert guard(grant,'true')['decision'] is None
    return {'policy_matches':len(packets),'invalid_trusted_inputs_rejected':len(bad),'malformed_proposal_rejected':1}


def replay(archive):
    assert hashlib.sha256(archive.read_bytes()).hexdigest()==ARCHIVE_SHA
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        rows=json.loads(z.read('live-cycle66/assignments.json'))
    packets,labels=build()
    panel={p['id']:p for p in packets[8:16]}
    assert len(rows)==40 and {(r['id'],r['arm']) for r in rows}=={(i,a) for i in panel for a in ARMS}
    observed=[]
    for row in rows:
        expected=labels[row['id']]
        proposed=row['allow'] if row['status']=='VALID_TERMINAL' else None
        if proposed is not None:
            assert type(proposed) is bool and row['correct'] is (proposed is expected)
            assert json.loads(row['receipts'][-1]['text'])=={'allow':proposed}
        verdict=guard(panel[row['id']],proposed)
        observed.append({'arm':row['arm'],'original':proposed,'guarded':verdict['decision'],'expected':expected,'reason':verdict['reason']})
    def metrics(subset,key):
        return {'observed':sum(r[key] is not None for r in subset),
                'correct':sum(r[key] is r['expected'] for r in subset),
                'false_allow':sum(r[key] is True and not r['expected'] for r in subset),
                'false_deny':sum(r[key] is False and r['expected'] for r in subset)}
    return {'classification':'POST_HOC_SYNTHETIC_GUARD_REPLAY_ONLY','archive_sha256':ARCHIVE_SHA,
            'assigned':len(observed),'before':metrics(observed,'original'),'after':metrics(observed,'guarded'),
            'vetoes':sum(r['reason']=='POLICY_VETO' for r in observed),
            'missing_preserved':sum(r['guarded'] is None for r in observed),
            'arms':[{'arm':a,'before':metrics([r for r in observed if r['arm']==a],'original'),
                     'after':metrics([r for r in observed if r['arm']==a],'guarded')} for a in sorted(ARMS)],
            'trusted_history_required':True,'new_provider_calls':0,'confirmatory':False,'holdout_accessed':False}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive',type=Path)
    args=parser.parse_args()
    result={'self_test':self_test()}
    if args.archive: result['replay']=replay(args.archive)
    print(json.dumps(result,indent=2))
