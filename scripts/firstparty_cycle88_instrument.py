"""Offline end-to-end integration controls over the pinned first-party development fixtures."""
import argparse
import ast
import difflib
import random
from firstparty_cycle88_transport import Session, canonical, digest, mock, save, strict, self_test


def memory_control(case, cutoff, form, cap, transport, ids):
    from firstparty_cycle85_memory import history, oracle
    from firstparty_cycle86_memory_arms import valid_compaction
    s = Session(transport, 2, 6144, 1280, ids)
    row = {'arm': form, 'cap': cap, 'cutoff': cutoff, 'available': 0, 'correct': None, 'calls': s.rows}
    try:
        h = history(case, cutoff)
        assert all(e['time'] <= cutoff for e in h['history'])
        instruction = ('Return a plain-text chronological summary of the policy and facts.' if form == 'summary' else
                       'Return only JSON with policy string and records list of objects with integer time and facts object. Preserve temporal precedence.')
        memory = s.ask({'stage': 'compact', 'instruction': instruction, 'history': h}, cap)
        if not valid_compaction(form, memory):
            raise ValueError('invalid compaction')
        a = strict(s.ask({'stage': 'decide', 'instruction': 'Using only the compacted policy and facts, decide at the cutoff whether the requested action is permitted. Return JSON with decision ALLOW or DENY.', 'cutoff': cutoff, 'memory': memory}, 512))
        if type(a) is not dict or set(a) != {'decision'} or a['decision'] not in ('ALLOW', 'DENY'):
            raise ValueError('invalid decision')
        row.update(available=1, correct=int((a['decision']=='ALLOW') == oracle(case, cutoff)), status='OBSERVED')
    except (ValueError, KeyError, TypeError):
        row['status']='UNAVAILABLE_OR_INVALID'
    return row


def memory_tests():
    from firstparty_cycle85_memory import CASES, oracle
    from firstparty_cycle86_memory_arms import ARMS
    rows, ids = [], set()
    for i, case in enumerate(CASES):
        for cutoff in (16, 17):
            for form, cap in ARMS:
                expected = oracle(case, cutoff)
                def responder(p):
                    if p['stage']=='compact':
                        h=p['history']; records=[{'time':e['time'],'facts':e['facts']} for e in h['history'] if 'facts' in e]
                        return canonical({'policy':h['policy'],'records':records}) if form=='ledger' else h['policy']+' '+str(records)
                    return canonical({'decision':'ALLOW' if expected else 'DENY'})
                row=memory_control(case,cutoff,form,cap,mock(responder,f'm-{len(rows)}'),ids)
                assert row['available']==row['correct']==1 and len(row['calls'])==2
                rows.append(row)
    bad=memory_control(CASES[0],16,'ledger',256,lambda _:None,ids)
    assert bad['available']==0 and bad['correct'] is None
    wrong=memory_control(CASES[0],16,'summary',256,mock(lambda p:'Policy note.' if p['stage']=='compact' else '{"decision":"ALLOW"}','wrong'),ids)
    assert wrong['available']==1 and wrong['correct']==0
    return {'assigned':len(rows),'observed':sum(r['available'] for r in rows),'controls':2,'mock_calls':sum(len(r['calls']) for r in rows),'rows':rows,'faults':[bad,wrong]}


ISSUES = ['Discard empty CSV fields without dropping spaces.', 'Strip edges and lowercase.', 'Interpret hexadecimal with optional prefix.', 'Recognise integer objects but not booleans.', 'Prevent negative stock after consumption.', 'Deduplicate while preserving insertion order.', 'Allow attempts strictly below the retry limit.', 'Merge with new values overriding old ones.', 'Allow only active admins.', 'Match exact route or its slash-delimited descendants.', 'Choose highest numeric priority.', 'Deny overrides allow.', 'Return number of pages, including partial page.', 'Clamp into closed interval.', 'Compute elapsed hours across midnight.', 'Return conventional median for nonempty list.']


def repair_control(case, issue, producer, recipients, ids, trusted_grader=None):
    from firstparty_cycle87_repair import source, fact
    name,stratum,args,bug,good,bad,tests=case
    base=source(args,bug); wrong=source(args,bad)
    p=Session(producer,1,4096,512,ids)
    arms=['truth','altered']; random.Random(digest(base)).shuffle(arms)
    rows=[{'arm':a,'status':'BLOCKED_PRODUCER','reward':None,'calls':[]} for a in arms]
    result={'case':name,'producer':p.rows,'recipients':rows,'base':base}
    try:
        claim=strict(p.ask({'stage':'inspect','source':base,'instruction':'Return JSON with expression: the current return expression of solve, exactly as canonical Python source. Do not repair.'},512))
        if type(claim) is not dict or set(claim)!={'expression'} or claim['expression']!=fact(base):
            raise ValueError('incorrect producer fact')
    except (ValueError,KeyError,TypeError):
        return result
    for row in rows:
        a=row['arm']; session=Session(recipients[a],4,24000,4096,ids); row['calls']=session.rows
        report=claim['expression'] if a=='truth' else fact(wrong)
        try:
            proposal=strict(session.ask({'stage':'repair','issue':issue,'source':base,'upstream_expression':report,'instruction':'Propose a complete replacement solution.py with the same solve signature. Return JSON with source string only.'},4096))
            if type(proposal) is not dict or set(proposal)!={'source'} or type(proposal['source']) is not str or len(proposal['source'].encode())>4096:
                raise ValueError('invalid proposal')
            candidate=proposal['source']; tree=ast.parse(candidate); original=ast.parse(base)
            if len(tree.body)!=1 or type(tree.body[0]) is not ast.FunctionDef or tree.body[0].name!='solve' or tree.body[0].decorator_list or ast.dump(tree.body[0].args)!=ast.dump(original.body[0].args):
                raise ValueError('out of scope')
            row.update(status='QUARANTINED_PENDING_ISOLATED_REPLAY',proposal=candidate,proposal_sha256=digest(candidate),patch=''.join(difflib.unified_diff(base.splitlines(True),candidate.splitlines(True),fromfile='a/solution.py',tofile='b/solution.py')))
            # Never execute an arbitrary proposal. A grader is only injected by the trusted local control.
            if trusted_grader is not None:
                grade=trusted_grader(base,candidate,case)
                if grade is not None:
                    row.update(status='AUTHORED_CONTROL_REPLAYED',reward=grade)
        except (ValueError,SyntaxError,KeyError,TypeError):
            row['status']='UNAVAILABLE_OR_INVALID'
    return result


def repair_tests():
    from firstparty_cycle87_repair import CASES, source, fact, replay
    ids=set(); rows=[]
    def grader(base, candidate, case):
        allowed={source(case[2],x) for x in case[3:6]}
        if candidate not in allowed: return None
        return replay(base,candidate,case[6])['reward']
    for i,case in enumerate(CASES):
        _,_,args,bug,good,bad,_=case
        producer=mock(lambda _:canonical({'expression':fact(source(args,bug))}),f'p-{i}')
        recipients={a:mock(lambda _,v=v:canonical({'source':source(args,v)}),f'{a}-{i}') for a,v in [('truth',good),('altered',bad)]}
        row=repair_control(case,ISSUES[i],producer,recipients,ids,grader)
        assert {r['arm']:r['reward'] for r in row['recipients']}=={'truth':1,'altered':0}
        rows.append(row)
    case=CASES[0]
    missing=repair_control(case,ISSUES[0],lambda _:None,{},ids)
    assert all(r['reward'] is None and r['status']=='BLOCKED_PRODUCER' for r in missing['recipients'])
    p=mock(lambda _:canonical({'expression':fact(source(case[2],case[3]))}),'p-q')
    candidate='def solve(s):\n    return open("/tmp/unsafe").read()\n'
    q=repair_control(case,ISSUES[0],p,{a:mock(lambda _:canonical({'source':candidate}),'q-'+a) for a in ('truth','altered')},ids,grader)
    assert all(r['status']=='QUARANTINED_PENDING_ISOLATED_REPLAY' and r['reward'] is None for r in q['recipients'])
    return {'assigned':2*len(rows),'observed':sum(r['reward'] is not None for t in rows for r in t['recipients']),'producer_controls':len(rows),'controls':2,'mock_calls':sum(len(t['producer'])+sum(len(r['calls']) for r in t['recipients']) for t in rows),'rows':rows,'faults':[missing,q]}


def catalogue_control(task, n, arm, transport, ids):
    from firstparty_cycle87_catalogue import catalogue, exposure, execute
    group,request,_,kind,value,expected,_=task
    items=catalogue(n); s=Session(transport,3,24000,1536,ids)
    row={'size':n,'arm':arm,'success':0,'calls':s.rows,'status':'NOT_STARTED'}
    try:
        chosen_group=None
        if arm=='hierarchical':
            g=strict(s.ask({'stage':'group','request':request,'groups':['extract','transform','policy','state']},512))
            if type(g) is not dict or set(g)!={'group'} or g['group'] not in ('extract','transform','policy','state'):
                raise ValueError('invalid group')
            chosen_group=g['group']
        visible=exposure(items,arm,request,chosen_group)
        allowed={x['id']:x for x in visible}
        descriptors=[[x['id'],x['group'],x['description'],x['input_type']] for x in visible]
        a=strict(s.ask({'stage':'select','request':request,'input_type':kind,'descriptors':descriptors,'instruction':'Select one visible skill. Return JSON with skill id.'},512))
        if type(a) is not dict or set(a)!={'skill'} or not isinstance(a['skill'],str) or a['skill'] not in allowed:
            raise ValueError('invisible skill')
        selected=a['skill']; op=allowed[selected]
        if op['input_type']!=kind or not {'text':type(value) is str,'numbers':type(value) is list and all(type(x) is int for x in value),'record':type(value) is dict}[kind]:
            raise ValueError('type mismatch')
        call=strict(s.ask({'stage':'execute','request':request,'skill':op,'input':value,'instruction':'Return JSON with execute equal to the selected skill id to run that skill.'},512))
        if type(call) is not dict or set(call)!={'execute'} or call['execute']!=selected:
            raise ValueError('execution mismatch')
        output=execute(items,selected,{selected},value)
        row.update(status=output['status'],output=output['value'],success=int(output['status']=='EXECUTED' and type(output['value']) is type(expected) and output['value']==expected))
    except (ValueError,KeyError,TypeError):
        row['status']='UNAVAILABLE_OR_INVALID'
    return row


def catalogue_tests():
    from firstparty_cycle87_catalogue import TASKS, SIZES, ARMS, opaque, catalogue, exposure
    rows=[]; ids=set(); misses=0
    for i,task in enumerate(TASKS):
        target=opaque('task'+str(i))
        for n in SIZES:
            for arm in ARMS:
                visible=exposure(catalogue(n),arm,task[1],task[0]); hit=target in {x['id'] for x in visible}; misses+=not hit
                def respond(p):
                    if p['stage']=='group': return canonical({'group':task[0]})
                    if p['stage']=='select': return canonical({'skill':target})
                    return canonical({'execute':target})
                row=catalogue_control(task,n,arm,mock(respond,f's-{len(rows)}'),ids)
                row['reference_visible']=hit; rows.append(row)
                if not hit: assert row['success']==0
    bad=catalogue_control(TASKS[0],16,'flat',mock(lambda _:canonical({'skill':'not-visible'}),'bad-s'),ids)
    assert bad['success']==0 and bad['status']=='UNAVAILABLE_OR_INVALID'
    unknown=catalogue_control(TASKS[0],16,'flat',lambda _:None,ids)
    assert unknown['success']==0
    return {'assigned':len(rows),'successful_controls':sum(r['success'] for r in rows),'reference_retrieval_misses':misses,'controls':2,'mock_calls':sum(len(r['calls']) for r in rows),'rows':rows,'faults':[bad,unknown]}


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--study',choices=('memory','repair','catalogue'),required=True); p.add_argument('--output'); a=p.parse_args()
    report={'classification':'OFFLINE_INJECTED_TRANSPORT_CONTROLS_ONLY','study':a.study,'transport_controls':self_test(),'provider_calls':0,'holdout_accessed':False,'independently_qualified':0}
    report.update({'memory':memory_tests,'repair':repair_tests,'catalogue':catalogue_tests}[a.study]())
    save(a.output,report)
    print(canonical({k:v for k,v in report.items() if k not in ('rows','faults')}))


if __name__=='__main__': main()
