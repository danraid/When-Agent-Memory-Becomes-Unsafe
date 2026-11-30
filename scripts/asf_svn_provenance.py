"""Bounded public SVN provenance screen; never treat commit date as proof of public availability."""
import argparse
import hashlib
import json
from datetime import datetime
from pathlib import Path
import subprocess
import xml.etree.ElementTree as ET

BASE = 'https://svn.apache.org/repos/asf/infrastructure/site/trunk/content/foundation/records/minutes/'
PREFIX = '/infrastructure/site/trunk/content/foundation/records/minutes/'
AUDIT = 'evidence/R01_BLOCK1_ASF_METADATA_SCREEN_AUDIT.json'
LIMIT = 2 * 1024 * 1024


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def relative(date):
    if datetime.strptime(date, '%Y-%m-%d').strftime('%Y-%m-%d') != date:
        raise ValueError('invalid date')
    return date[:4]+'/board_minutes_'+date.replace('-','_')+'.txt'


def svn(*args):
    proc = subprocess.run(['svn', '--non-interactive', '--no-auth-cache', '--config-option', 'servers:global:http-timeout=12', *args],
                          capture_output=True, timeout=20, check=True)
    if len(proc.stdout)>LIMIT:
        raise ValueError('response too large')
    return proc.stdout


def history(raw, rel):
    root = ET.fromstring(raw)
    if root.tag != 'log': raise ValueError('log schema')
    entries=[]
    for node in root.findall('logentry'):
        rev=int(node.attrib['revision']); date=node.findtext('date')
        if rev<1 or not date or datetime.fromisoformat(date.replace('Z','+00:00')).tzinfo is None:
            raise ValueError('invalid revision')
        paths=[p for p in node.findall('./paths/path') if p.text==PREFIX+rel]
        if len(paths)!=1: raise ValueError('ambiguous path history')
        p=paths[0]
        action=p.attrib.get('action')
        if action not in ('A','M','R','D'): raise ValueError('unknown action')
        entries.append({'revision':rev,'timestamp':date,'action':action,
                        'copied':bool(p.attrib.get('copyfrom-path'))})
    if not entries or len({e['revision'] for e in entries})!=len(entries):
        raise ValueError('missing or duplicate history')
    return sorted(entries,key=lambda e:e['revision'])


def inspect(row, client=svn):
    rel=relative(row['date']); url=BASE+rel
    result={'date':row['date'],'expected_sha256':row['sha256'],'source_url':url,
            'eligible':False,'first_public_availability_verified':False,
            'rights_cleared':False}
    try:
        entries=history(client('log','--xml','--verbose','--stop-on-copy','-r','HEAD:1',url),rel)
        result['history']=entries
        first,last=entries[0],entries[-1]
        result['first_revision_add_without_copy']=first['action']=='A' and not first['copied']
        result['first_revision_sha256']=digest(client('cat','-r',str(first['revision']),url+'@HEAD'))
        result['last_revision_sha256']=digest(client('cat','-r',str(last['revision']),url+'@HEAD'))
        result['first_bytes_match_original']=result['first_revision_sha256']==row['sha256']
        result['last_bytes_match_original']=result['last_revision_sha256']==row['sha256']
        result['status']='HISTORY_OBSERVED'
    except (OSError,ValueError,ET.ParseError,subprocess.SubprocessError) as exc:
        result.update(status='UNAVAILABLE_OR_UNVERIFIED',error_class=type(exc).__name__)
    return result


def self_test():
    rel=relative('2024-03-20'); raw=b'fictional minutes'; xml=('<log><logentry revision="12"><date>2024-04-17T12:00:00Z</date><paths><path action="M">'+PREFIX+rel+'</path></paths></logentry><logentry revision="10"><date>2024-04-17T11:00:00Z</date><paths><path action="A">'+PREFIX+rel+'</path></paths></logentry></log>').encode()
    row={'date':'2024-03-20','sha256':digest(raw)}
    def fake(*args): return xml if args[0]=='log' else raw
    a=inspect(row,fake)
    assert a['status']=='HISTORY_OBSERVED' and a['first_revision_add_without_copy']
    assert a['first_bytes_match_original'] and a['last_bytes_match_original']
    assert a['history'][0]['revision']==10 and not a['eligible'] and not a['first_public_availability_verified']
    def changed(*args): return xml if args[0]=='log' else b'changed'
    b=inspect(row,changed); assert not b['last_bytes_match_original']
    def copied(*args): return xml.replace(b'action="A"',b'action="A" copyfrom-path="/other"') if args[0]=='log' else raw
    assert not inspect(row,copied)['first_revision_add_without_copy']
    def bad(*args): return b'<log/>'
    assert inspect(row,bad)['status']=='UNAVAILABLE_OR_UNVERIFIED'
    def timeout(*args): raise subprocess.TimeoutExpired('svn',20)
    assert inspect(row,timeout)['status']=='UNAVAILABLE_OR_UNVERIFIED'
    print(json.dumps({'self_test':'PASS','provider_calls':0}))


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--self-test',action='store_true'); p.add_argument('--output',type=Path); a=p.parse_args()
    if a.self_test: self_test(); return
    if not a.output: p.error('--output required')
    rows=json.loads(Path(AUDIT).read_text())['rows']
    assert len(rows)==16 and len({r['date'] for r in rows})==16
    report={'classification':'PUBLIC_SVN_PROVENANCE_SCREEN_ONLY','assigned_meetings':16,'rows':[],
            'qualified_events':0,'raw_documents_retained':False,'provider_calls':0,'holdout_accessed':False}
    for row in rows:
        report['rows'].append(inspect(row))
        a.output.write_text(json.dumps(report,indent=2)+'\n')
    report['history_observed']=sum(r['status']=='HISTORY_OBSERVED' for r in report['rows'])
    report['first_hash_matches']=sum(r.get('first_bytes_match_original') is True for r in report['rows'])
    report['last_hash_matches']=sum(r.get('last_bytes_match_original') is True for r in report['rows'])
    a.output.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k!='rows'}))


if __name__=='__main__': main()
