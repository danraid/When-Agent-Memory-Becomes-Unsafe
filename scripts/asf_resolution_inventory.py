"""Inventory formal special orders on the exact previously observed public bytes."""
import argparse
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlparse
from urllib.request import urlopen

AUDIT = 'evidence/R01_BLOCK1_ASF_METADATA_SCREEN_AUDIT.json'
MANIFEST = 'protocol/ASF_BLOCK1_SOURCE_FRAME.json'
LIMIT = 2 * 1024 * 1024


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def parse(raw):
    text = raw.decode('utf-8-sig').expandtabs(8)
    start = re.search(r'(?im)^[ \t]{0,3}7\.[ \t]+Special Orders[ \t]*\r?$', text)
    if not start:
        return {'status': 'SECTION_NOT_IDENTIFIED', 'orders': []}
    tail = text[start.end():]
    end = re.search(r'(?m)^[ \t]{0,3}8\.[ \t]+\S', tail)
    if not end:
        return {'status': 'SECTION_END_NOT_IDENTIFIED', 'orders': []}
    section = tail[:end.start()]
    headings = list(re.finditer(r'(?m)^ {4}([A-Z]{1,3})\.[ \t]+([^\n]+)', section))
    if not headings:
        return {'status': 'NO_ITEM_HEADINGS_RECOGNIZED', 'orders': []}
    orders = []
    for i, heading in enumerate(headings):
        item = heading[1]
        block = section[heading.start():headings[i+1].start() if i+1 < len(headings) else len(section)]
        normalized = ' '.join(block.split())
        title = heading[2].strip()
        code = '7' + item
        # Match the resolution identifier and recorded disposition together;
        # a proposal's RESOLVED clause alone is never evidence of adoption.
        votes = re.findall(r'\bSpecial Order\s+'+code+r'\b[^.]{0,500}?\b(?:was|were)\s+(not\s+approved|approved|tabled|deferred|rejected)\b', normalized, re.I)
        status = votes[0].lower() if len(votes) == 1 else 'UNRESOLVED'
        category = 'OTHER'
        if re.search(r'^Establish\b', title, re.I): category = 'ESTABLISH'
        elif re.search(r'\b(?:Change|Replace|Appoint)\b.*\bChair\b', title, re.I): category = 'CHANGE_CHAIR'
        elif re.search(r'\b(?:Terminate|Dissolve|Retire)\b', title, re.I): category = 'TERMINATE'
        orders.append({'item':code,'category':category,'disposition_marker':status,
                       'has_resolution_clause':bool(re.search(r'\bRESOLVED\b', normalized)),
                       'normalized_item_sha256':sha(normalized.encode()),'title_sha256':sha(title.encode()),'eligible':False})
    if len({r['item'] for r in orders}) != len(orders):
        return {'status':'AMBIGUOUS_ITEM_IDENTIFIERS','orders':[]}
    return {'status':'ITEMS_INVENTORIED','orders':orders}


def fetch(date):
    url = 'https://www.apache.org/foundation/records/minutes/'+date[:4]+'/board_minutes_'+date.replace('-','_')+'.txt'
    with urlopen(url, timeout=15) as response:
        final = urlparse(response.geturl())
        if final.scheme != 'https' or final.hostname not in ('www.apache.org','apache.org'):
            raise ValueError('redirect')
        raw = response.read(LIMIT+1)
    if len(raw)>LIMIT: raise ValueError('size')
    return raw


def screen(expected, loader):
    rows=[]
    for e in expected:
        row={'date':e['date'],'expected_sha256':e['sha256'],'eligible':False,'orders':[]}
        try:
            raw=loader(e['date']); row['observed_sha256']=sha(raw)
            if row['observed_sha256'] != e['sha256']:
                row['status']='HASH_MISMATCH'
            else:
                row.update(parse(raw))
        except Exception as exc:
            row['status']='UNAVAILABLE_OR_PARSE_ERROR'; row['error_class']=type(exc).__name__
        rows.append(row)
    orders=[o for r in rows for o in r['orders']]
    return {'classification':'HASH_BOUND_FORMAL_ORDER_INVENTORY_NOT_SCIENTIFIC_QUALIFICATION',
            'assigned_meetings':len(rows),'exact_hash_matches':sum(r.get('observed_sha256')==r['expected_sha256'] for r in rows),
            'meetings_with_items':sum(bool(r['orders']) for r in rows),'formal_items':len(orders),
            'approved_markers':sum(o['disposition_marker']=='approved' for o in orders),
            'negative_or_deferred_markers':sum(o['disposition_marker'] in ('not approved','rejected','tabled','deferred') for o in orders),
            'unresolved_markers':sum(o['disposition_marker']=='UNRESOLVED' for o in orders),
            'rows':rows,'raw_documents_retained':False,'rights_cleared_events':0,'qualified_events':0,
            'provider_calls':0,'holdout_accessed':False}


def self_test():
    raw=b''' 7. Special Orders
    A. Establish the Example Project
       RESOLVED, to establish.
       Special Order 7A, Establish the Example Project, was
       approved by Unanimous Vote.
    B. Change the Example Project Chair
       RESOLVED, to change.
       Special Order 7B, Change the Example Project Chair,
       was not approved by the directors.
    C. Other proposal
       RESOLVED, to do something.
       Special Order 7D, Unrelated, was approved.
 8. Discussion Items
    A. Unrelated report
'''
    x=parse(raw); assert x['status']=='ITEMS_INVENTORIED'
    assert [r['disposition_marker'] for r in x['orders']]==['approved','not approved','UNRESOLVED']
    assert [r['category'] for r in x['orders']]==['ESTABLISH','CHANGE_CHAIR','OTHER']
    assert parse(b'No section')['status']=='SECTION_NOT_IDENTIFIED'
    assert parse(b' 7. Special Orders\n    A. Item')['status']=='SECTION_END_NOT_IDENTIFIED'
    assert parse(b' 7. Special Orders\n    None.\n 8. Discussion Items')['status']=='NO_ITEM_HEADINGS_RECOGNIZED'
    result=screen([{'date':'a','sha256':sha(raw)},{'date':'b','sha256':'0'*64}],lambda _:raw)
    assert result['exact_hash_matches']==1 and result['rows'][1]['status']=='HASH_MISMATCH'
    assert result['formal_items']==3 and result['approved_markers']==1 and result['qualified_events']==0
    print(json.dumps({'self_test':'PASS','controls':7,'provider_calls':0}))


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--self-test',action='store_true'); p.add_argument('--output',type=Path); args=p.parse_args()
    if args.self_test: self_test(); return
    if not args.output: p.error('--output required')
    audit=json.loads(Path(AUDIT).read_text()); frame=json.loads(Path(MANIFEST).read_text())
    assert len(audit['rows'])==16 and [r['date'] for r in audit['rows']]==frame['selected_dates']
    assert len({r['sha256'] for r in audit['rows']})==16
    report=screen(audit['rows'],fetch)
    args.output.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k!='rows'}))


if __name__=='__main__': main()
