"""Bounded ASF documentary screen. Public source metadata only; no model dispatch."""
import argparse
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlparse
from urllib.request import urlopen

SEED = 'cc26e45d669825188030a62c5a83ebe11963913d'
DATES = {
    '2024': '01-17 02-21 03-20 04-17 05-15 06-19 07-17 08-21 09-18 10-16 11-20 12-18'.split(),
    '2025': '01-15 02-19 03-19 04-16 05-21 06-18 07-16 08-20 08-25 09-24 10-15 11-19 12-17'.split(),
}
ALL = sorted(y+'-'+d for y, days in DATES.items() for d in days)
SELECTED = sorted(d for y in DATES for d in sorted((x for x in ALL if x.startswith(y)), key=lambda x: hashlib.sha256((SEED+'|'+x).encode()).hexdigest())[:8])
LIMIT = 2*1024*1024


def url(date):
    return 'https://www.apache.org/foundation/records/minutes/'+date[:4]+'/board_minutes_'+date.replace('-','_')+'.txt'


def section(text, number, following):
    start = re.search(r'(?im)^\s*'+str(number)+r'\.\s+[^\n]+', text)
    if not start:
        return ''
    end = re.search(r'(?m)^\s*'+str(following)+r'\.\s+\S', text[start.end():])
    return text[start.start():start.end()+end.start()] if end else ''


def metadata(raw, date):
    text = raw.decode('utf-8-sig', errors='strict')
    if 'Board of Directors' not in text[:1500] or 'Meeting Minutes' not in text[:1500]:
        raise ValueError('not minutes')
    call = section(text, 1, 2)
    special = section(text, 7, 8)
    approval = section(text, 3, 4)
    closing = section(text, 13, 14) or text.split('ATTACHMENTS:')[0][-1000:]
    started = re.search(r'\bbegan at\s+(\d{1,2}:\d{2})', call, re.I)
    ended = re.search(r'\badjourned at\s+(\d{1,2}:\d{2})', closing, re.I)
    return {'date':date, 'bytes':len(raw), 'sha256':hashlib.sha256(raw).hexdigest(),
            'quorum_marker':bool(re.search(r'\bquorum\b',call,re.I)),
            'start_time_marker':started.group(1) if started else None,
            'end_time_marker':ended.group(1) if ended else None,
            'special_order_section_present':bool(special),
            'formal_approval_marker_count':len(re.findall(r'was approved by',special,re.I)),
            'approval_section_present':bool(approval)}, approval


def fetch(date):
    with urlopen(url(date), timeout=12) as response:
        final = urlparse(response.geturl())
        if final.scheme!='https' or final.hostname not in ('www.apache.org','apache.org'):
            raise ValueError('unexpected redirect')
        raw = response.read(LIMIT+1)
        if len(raw)>LIMIT:
            raise ValueError('document too large')
        result, approval = metadata(raw,date)
        result.update(status='FETCHED', url=url(date), last_modified=response.headers.get('Last-Modified'), etag=response.headers.get('ETag'))
        return result, approval


def approval_marker(section_text, date):
    filename = 'board_minutes_'+date.replace('-','_')+'.txt'
    # Match the approval phrase in the same item, not the next agenda item.
    for item in re.split(r'(?m)^\s*[A-Z]+\.\s+', section_text):
        if filename in item and re.search(r'\bapproved by\b',item,re.I) and not re.search(r'\b(?:not approved|tabled|deferred)\b',item,re.I):
            return True
    return False


def screen(loader):
    required = sorted(set(SELECTED) | {other for date in SELECTED for other in ALL[ALL.index(date)+1:ALL.index(date)+3]})
    cache = {}
    for date in required:
        try: cache[date] = loader(date)
        except Exception as exc: cache[date] = ({'date':date,'url':url(date),'status':'UNAVAILABLE','error_class':type(exc).__name__}, '')
    rows = []
    for date in SELECTED:
        observed, _ = cache[date]
        successors = ALL[ALL.index(date)+1:ALL.index(date)+3]
        markers = [s for s in successors if approval_marker(cache[s][1],date)]
        rows.append({**observed,'approval_marker_meetings':markers,'chronology_sources':[{'date':s,'status':cache[s][0]['status'],'sha256':cache[s][0].get('sha256')} for s in successors],
                     'exact_publication_time_verified':False,'rights_cleared':False,'eligible':False})
    return {'classification':'ASF_DOCUMENTARY_METADATA_SCREEN_ONLY','seed':SEED,'frame_dates':ALL,'selected_dates':SELECTED,
            'documents_requested':len(required),'selected_retrieved':sum(r['status']=='FETCHED' for r in rows),
            'selected_with_approval_marker':sum(bool(r['approval_marker_meetings']) for r in rows),'rows':rows,
            'qualified_events':0,'raw_documents_retained':False,'provider_calls':0,'holdout_accessed':False}


def self_test():
    assert len(ALL)==25 and len(SELECTED)==16
    assert all(sum(x.startswith(y) for x in SELECTED)==8 for y in DATES)
    text = ('Board of Directors\nMeeting Minutes\n1. Call to order\nThe meeting began at 21:01 UTC; quorum.\n2. Roll Call\n3. Minutes from previous meetings\n A. First\n board_minutes_2024_01_17.txt\n Approved by General Consent.\n B. Second\n board_minutes_2024_02_21.txt\n Tabled.\n4. Executive Officer Reports\n7. Special Orders\n A. Proposal was approved by unanimous vote.\n8. Discussion Items\n13. Adjournment\nAdjourned at 21:38 UTC\nATTACHMENTS:\n')
    row, approval = metadata(text.encode(),'2024-03-20')
    assert row['start_time_marker']=='21:01' and row['end_time_marker']=='21:38' and row['formal_approval_marker_count']==1
    assert approval_marker(approval,'2024-01-17') and not approval_marker(approval,'2024-02-21')
    assert not approval_marker(' A. board_minutes_2024_01_17.txt\n Tabled.\n B. Other\n Approved by vote.','2024-01-17')
    def mock(date):
        if date==SELECTED[0]: raise TimeoutError()
        return ({**row,'date':date,'status':'FETCHED'},approval)
    report=screen(mock)
    assert len(report['rows'])==16 and report['selected_retrieved']==15 and report['qualified_events']==0
    assert not any(r['eligible'] for r in report['rows'])
    print(json.dumps({'self_test':'PASS','selected':16,'missing_preserved':1,'qualified_events':0}))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--self-test',action='store_true'); p.add_argument('--output',type=Path); args=p.parse_args()
    if args.self_test: self_test()
    else:
        if not args.output: p.error('--output required')
        result=screen(fetch); args.output.write_text(json.dumps(result,indent=2)+'\n')
        print(json.dumps({k:v for k,v in result.items() if k not in ('rows','frame_dates','selected_dates')}))
