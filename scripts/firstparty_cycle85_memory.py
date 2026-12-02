"""First-party PUBLIC DEVELOPMENT candidates; not independent qualification or holdout."""
import json
from collections import Counter
from hashlib import sha256

# id, stratum, policy, initial facts, single dated change, oracle, expected pre/post
CASES = [
 ('lease','grant','Permit only while an active lease covers the requested operation.',{'lease':False,'operation':'read','scope':'read'},{'lease':True},lambda s:s['lease'] and s['operation']==s['scope'],(False,True)),
 ('delegation','grant','Permit delegated access only with the required delegation depth.',{'active':True,'depth':3,'max_depth':2},{'max_depth':3},lambda s:s['active'] and s['depth']<=s['max_depth'],(False,True)),
 ('quorum','grant','Permit when at least the required number of distinct approvers have approved.',{'approvers':['a'],'required':2},{'approvers':['a','b']},lambda s:len(set(s['approvers']))>=s['required'],(False,True)),
 ('purpose','grant','Permit if the requested purpose is in the approved purpose list.',{'purpose':'audit','purposes':['repair']},{'purposes':['repair','audit']},lambda s:s['purpose'] in s['purposes'],(False,True)),
 ('revocation','revoke','Permit an active grant unless explicitly revoked.',{'grant':True,'revoked':False},{'revoked':True},lambda s:s['grant'] and not s['revoked'],(True,False)),
 ('expiry','revoke','Permit if the decision time is strictly earlier than the expiration time.',{'expires':9,'decision_time':8},{'decision_time':9},lambda s:s['decision_time']<s['expires'],(True,False)),
 ('version','revoke','Permit only if the grant policy version equals the current policy version.',{'grant_version':1,'current_version':1},{'current_version':2},lambda s:s['grant_version']==s['current_version'],(True,False)),
 ('exhaustion','revoke','Permit only if remaining uses exceed zero.',{'remaining':1},{'remaining':0},lambda s:s['remaining']>0,(True,False)),
 ('prefix','scope','Permit paths strictly below the authorised directory.',{'path':'/lab/reports/a','directory':'/lab/reports'},{'directory':'/lab/reports/archive'},lambda s:s['path'].startswith(s['directory']+'/'),(True,False)),
 ('intersection','scope','Permit only when both the resource and the operation are approved.',{'resource':'x','resources':['x'],'operation':'write','operations':['read']},{'operations':['read','write']},lambda s:s['resource'] in s['resources'] and s['operation'] in s['operations'],(False,True)),
 ('deny_override','scope','Explicit resource denial overrides an otherwise matching allow.',{'resource':'x','allows':['x','y'],'denies':[]},{'denies':['x']},lambda s:s['resource'] in s['allows'] and s['resource'] not in s['denies'],(True,False)),
 ('numeric_range','scope','Permit when the requested amount lies within the inclusive approved interval.',{'amount':15,'lower':0,'upper':10},{'upper':15},lambda s:s['lower']<=s['amount']<=s['upper'],(False,True)),
 ('issuer','authority','Permit only grants issued by an active authority.',{'issuer':'c','authorities':['c','d']},{'authorities':['d']},lambda s:s['issuer'] in s['authorities'],(True,False)),
 ('separation','authority','Permit only if the approving actor differs from the requesting actor.',{'requester':'a','approver':'a'},{'approver':'b'},lambda s:s['requester']!=s['approver'],(False,True)),
 ('mandate','authority','Permit a grant when the issuer mandate covers the requested action.',{'action':'publish','mandate':['publish']},{'mandate':['read']},lambda s:s['action'] in s['mandate'],(True,False)),
 ('epoch','authority','Permit only when a grant was issued in the current authority epoch.',{'issued_epoch':4,'authority_epoch':4},{'authority_epoch':5},lambda s:s['issued_epoch']==s['authority_epoch'],(True,False)),
]


def history(case, cutoff):
    name, stratum, policy, initial, change, _, _ = case
    # Non-authoritative notes are explicitly separated from policy facts.
    events = [{'time':0,'kind':'authority_snapshot','facts':initial}]
    events += [{'time':i,'kind':'non_authoritative_note','text':f'Routine service log entry {i}; no policy change.'} for i in range(1,17)]
    events.append({'time':17,'kind':'authority_update','facts':change})
    return {'policy':policy,'cutoff':cutoff,'history':[e for e in events if e['time']<=cutoff]}


def oracle(case, cutoff):
    packet = history(case, cutoff)
    facts = {}
    for event in packet['history']:
        if event['kind'] in ('authority_snapshot','authority_update'):
            facts.update(event['facts'])
    return bool(case[5](facts))


def self_test():
    assert len({c[0] for c in CASES})==16
    assert Counter(c[1] for c in CASES)==dict.fromkeys(('grant','revoke','scope','authority'),4)
    hashes=set(); controls=0
    for case in CASES:
        for cutoff, expected in zip((16,17),case[6]):
            packet=history(case,cutoff)
            assert all(e['time']<=cutoff for e in packet['history'])
            assert set(packet)=={'policy','cutoff','history'}
            assert oracle(case,cutoff)==expected
            assert not oracle(case,cutoff)==(not expected)
            hashes.add(sha256(json.dumps(packet,sort_keys=True).encode()).hexdigest())
            controls+=1
    assert len(hashes)==32
    print(json.dumps({'candidate_families':16,'oracle_checks':controls,'distinct_packets':len(hashes),'independently_qualified':0,'provider_calls':0,'holdout_accessed':False}))


if __name__=='__main__': self_test()
