"""Predeclared publication-phase AI appraisal; no holdout, retry or route fallback."""
import argparse
import hashlib
import json
import os
from decimal import Decimal as D
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, build_opener, HTTPRedirectHandler
from firstparty_cycle92_review import packet, canonical, digest, validate

MODELS = ('anthropic/claude-sonnet-4.6', 'nvidia/nemotron-3-ultra-550b-a55b')
TAGS = ('amazon-bedrock/global', 'deepinfra/fp4')
PHASE = 'publication-review-20261208'
ALLOWED_TAGS = dict(zip(MODELS, TAGS))
API = 'https://openrouter.ai/api/v1/'
LIMIT = 8192
SLOT = D('0.80')
PRICE = {'prompt': 4, 'completion': 20, 'request': 0}

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def request(path, key, payload=None):
    req = Request(API+path, data=None if payload is None else canonical(payload).encode(), headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'})
    try:
        with build_opener(NoRedirect()).open(req, timeout=180) as resp:
            raw=resp.read(8*1024*1024+1)
            if len(raw)>8*1024*1024: raise ValueError('oversize')
            return resp.status,json.loads(raw)
    except HTTPError as exc:
        return exc.code,{'body_sha256':hashlib.sha256(exc.read(65536)).hexdigest()}
    except Exception as exc:
        return None,{'error_class':type(exc).__name__}


def bound(prompt):
    # Conservative UTF-8 bytes + framing margin; not a certified tokenizer.
    return len(prompt.encode())+2048


def reserve(prompt):
    # Account for base input plus possible cache writes, and output plus possible
    # separate reasoning billing, then 10% margin. No tools/media/cache directives.
    return (D(bound(prompt))*D('11')+D(LIMIT)*D('40'))/D(1000000)*D('1.10')


def eligible(e, model, n):
    try:
        p=e['pricing']; params=set(e['supported_parameters'])
        if e.get('safety_retention') is not False or e.get('tag') != ALLOWED_TAGS.get(model): return False
        if e['model_id']!=model or e.get('status')!=0 or not isinstance(e.get('tag'),str) or not e['tag'] or not isinstance(e.get('provider_name'),str): return False
        if not {'temperature','max_tokens','response_format','reasoning'}<=params: return False
        if e['context_length']<n+LIMIT or e['max_completion_tokens']<LIMIT or (e.get('max_prompt_tokens') is not None and e['max_prompt_tokens']<n): return False
        a,b=D(str(p['prompt'])),D(str(p['completion']))
        if not (0<=a<=D('0.000004') and 0<=b<=D('0.000020') and D(str(p.get('request',0)))==0): return False
        for k,cap in [('input_cache_read','0.000004'),('input_cache_write','0.000007'),('internal_reasoning','0.000020')]:
            if not 0<=D(str(p.get(k,0)))<=D(cap): return False
        return True
    except (KeyError,TypeError,ValueError,ArithmeticError): return False


def route(endpoints,model,n):
    es=[e for e in endpoints if eligible(e,model,n)]
    return sorted(es,key=lambda e:(D(str(e['pricing']['prompt']))+D(str(e['pricing']['completion'])),e['tag']))[0] if es else None


def payload(model,tag,prompt):
    return {'model':model,'messages':[{'role':'user','content':prompt}], 'temperature':0,'max_tokens':LIMIT,'stream':False,'response_format':{'type':'json_object'},'reasoning':{'enabled':False},'provider':{'only':[tag],'allow_fallbacks':False,'require_parameters':True,'data_collection':'deny','zdr':True,'max_price':PRICE}}


def score(d,model,endpoint,ids,n,seen):
    if not isinstance(d,dict): raise ValueError('response')
    rid=d['id']; u=d['usage']; c=d['choices']; choice=c[0]
    if d['model']!=model or not isinstance(rid,str) or not rid or rid in seen or len(c)!=1: raise ValueError('identity')
    if str(d.get('provider','')).casefold()!=endpoint['provider_name'].casefold(): raise ValueError('provider mismatch')
    seen.add(rid)
    inp,out=u['prompt_tokens'],u['completion_tokens']
    if type(inp) is not int or type(out) is not int or not 0<=inp<=n or not 0<=out<=LIMIT: raise ValueError('usage')
    if choice['finish_reason']!='stop': raise ValueError('incomplete')
    return validate(choice['message']['content'],ids)


def run(study,output,key,transport=request,material=None):
    p=packet(study) if material is None else material; ids={x['id'] for x in p['candidates']}
    prompt=canonical({'instruction':'Independently appraise all 16 development candidates for construct validity and substantive mechanism diversity against the scope and shared context. Do not solve tasks or infer treatment performance. PASS means supported by the material; REVISE means a specific flaw; ABSTAIN means insufficient evidence. Distinctness does not prove provenance. Return only JSON object with reviews array of 16 objects with keys id, construct, distinctness, reason. Reasons concise, at most 400 characters. No other keys.', 'material':p})
    n=bound(prompt); estimate=reserve(prompt)
    report={'phase':PHASE,'classification':'AI_CONSTRUCT_APPRAISAL_ONLY','authorised_phase_cap_usd':'5.00','assigned_reservation_this_study_usd':'1.60','source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'packet_sha256':digest(p),'billing_verified':True,'study':study,'packet':p,'assigned_candidates':len(ids),'prompt_sha256':digest(prompt),'input_token_proxy':n,'reserved_per_slot_usd':str(SLOT),'estimated_bound_per_slot_usd':str(estimate),'max_inference_calls':2,'attempted_calls':0,'reserved_usd':'0','observed_cost_usd':'0','known_cost_lower_bound_usd':'0','qualified_families':0,'holdout_accessed':False,'reviewer_slots':[{'model':m,'status':'NOT_STARTED'} for m in MODELS]}
    def save():
        tmp=output.with_suffix('.tmp'); tmp.write_text(canonical(report)+'\n'); tmp.replace(output)
    save()
    if len(ids)!=16 or estimate>SLOT or not key:
        report['blocker']='INPUT_BUDGET_OR_SECRET'; save(); return report
    status,data=transport('endpoints/zdr',key); report['zdr_catalogue_http_status']=status
    if status!=200 or not isinstance(data.get('data'),list):
        report['blocker']='ZDR_CATALOGUE_UNAVAILABLE'; save(); return report
    routes=[route(data['data'],m,n) for m in MODELS]
    for row,e in zip(report['reviewer_slots'],routes):
        row['route']=e; row['status']='ROUTE_ELIGIBLE' if e else 'NO_ELIGIBLE_ROUTE'
    save()
    if not all(routes):
        report['blocker']='TWO_FIXED_ZDR_ROUTES_NOT_AVAILABLE'; save(); return report
    seen=set(); cost_total=D(0)
    for row,e in zip(report['reviewer_slots'],routes):
        m=row['model']; req=payload(m,e['tag'],prompt)
        row.update(status='RESERVED',payload=req,payload_sha256=digest(req)); report['attempted_calls']+=1; report['reserved_usd']=str(SLOT*report['attempted_calls']); report['billing_verified']=False; report['observed_cost_usd']=None; save()
        status,d=transport('chat/completions',key,req); row.update(http_status=status,receipt=d); save()
        if status!=200:
            row['status']='HTTP_OR_TRANSPORT_FAILURE'; save()
            report['blocker']='UNVERIFIED_ATTEMPT_STOP'; save(); break
        try:
            cost=D(str(d['usage']['cost']))
            if not cost.is_finite() or cost<0 or cost>SLOT: raise ValueError('cost outside reserve')
            cost_total+=cost; row['observed_cost_usd']=str(cost); report['observed_cost_usd']=str(cost_total); report['known_cost_lower_bound_usd']=str(cost_total); report['billing_verified']=True; save()
        except (KeyError,ValueError,TypeError,ArithmeticError):
            row['status']='COST_UNVERIFIED_STOP'; report['blocker']='UNVERIFIED_ATTEMPT_STOP'; save(); break
        try:
            row['reviews']=score(d,m,e,ids,n,seen); row['status']='VALID_APPRAISAL'
        except (KeyError,ValueError,TypeError,IndexError,AttributeError):
            row['status']='INVALID_APPRAISAL'
        save()
    return report


def self_test():
    import tempfile
    p={'scope':'synthetic control','shared_context':{},'candidates':[{'id':f'R{i+1:02}','case':{}} for i in range(16)]}
    e={'model_id':MODELS[0],'tag':TAGS[0],'provider_name':'Test A','status':0,'context_length':131072,'max_completion_tokens':8192,'supported_parameters':['temperature','max_tokens','response_format','reasoning'],'safety_retention':False,'pricing':{'prompt':'0.000003','completion':'0.000015','request':'0','input_cache_write':'0.000006'}}
    f={**e,'model_id':MODELS[1],'tag':TAGS[1],'provider_name':'Test B'}
    assert eligible(e,MODELS[0],32000)
    for bad in ({**e,'safety_retention':True},{**e,'safety_retention':None},{**e,'tag':'unapproved-route'},{**e,'status':-5},{**e,'max_completion_tokens':4096},{**e,'pricing':{**e['pricing'],'prompt':'0.000005'}},{**e,'pricing':{**e['pricing'],'request':'0.01'}},{**e,'pricing':{**e['pricing'],'input_cache_write':'0.000008'}},{**e,'supported_parameters':['temperature','max_tokens']}): assert not eligible(bad,MODELS[0],32000)
    assert route([e],MODELS[1],32000) is None
    assert reserve('x'*33000)<=SLOT and reserve('x'*48000)>SLOT
    a=payload(MODELS[0],'test-a','control'); assert a['provider']['zdr'] and a['provider']['data_collection']=='deny' and a['provider']['allow_fallbacks'] is False
    rows=[{'id':x['id'],'construct':'REVISE','distinctness':'ABSTAIN','reason':'control'} for x in p['candidates']]
    calls=[]
    def fake(path,key,req=None):
        if path=='endpoints/zdr': return 200,{'data':[e,f]}
        calls.append(req); model=req['model']; selected=e if model==MODELS[0] else f
        return 200,{'id':str(len(calls)),'model':model,'provider':selected['provider_name'],'usage':{'cost':0.01,'prompt_tokens':100,'completion_tokens':100},'choices':[{'finish_reason':'stop','message':{'content':canonical({'reviews':rows})}}]}
    with tempfile.TemporaryDirectory() as d:
        out=Path(d)/'good.json'; r=run('memory',out,'dummy',fake,p); assert r['attempted_calls']==2 and r['observed_cost_usd']=='0.02' and all(x['status']=='VALID_APPRAISAL' for x in r['reviewer_slots'])
        r=run('memory',Path(d)/'blocked.json','dummy',lambda *_:(200,{'data':[e]}),p); assert r['attempted_calls']==0 and r['blocker']=='TWO_FIXED_ZDR_ROUTES_NOT_AVAILABLE'
        r=run('memory',Path(d)/'http.json','dummy',lambda path,*_:(200,{'data':[e,f]}) if path=='endpoints/zdr' else (429,{}),p); assert r['attempted_calls']==1 and r['reviewer_slots'][0]['http_status']==429 and r['billing_verified'] is False and r['observed_cost_usd'] is None
        def no_cost(path,*args):
            s,r=fake(path,*args)
            if path!='endpoints/zdr': del r['usage']['cost']
            return s,r
        r=run('memory',Path(d)/'cost.json','dummy',no_cost,p); assert r['attempted_calls']==1 and r['reviewer_slots'][0]['status']=='COST_UNVERIFIED_STOP' and not r['billing_verified']
    print(canonical({'self_test':'PASS','control_groups':17,'provider_calls':0}))


if __name__=='__main__':
    a=argparse.ArgumentParser(); a.add_argument('--self-test',action='store_true'); a.add_argument('--study',choices=('memory','repair','catalogue')); a.add_argument('--output',type=Path); args=a.parse_args()
    if args.self_test: self_test()
    else:
        if os.getenv('PUBLICATION_REVIEW_AUTHORIZED')!='1' or not args.study or not args.output or args.output.exists(): raise SystemExit('not authorized or invalid output')
        r=run(args.study,args.output,os.getenv('OPENROUTER') or os.getenv('OPENROUTER_API_KEY'))
        print(canonical({k:r.get(k) for k in ('phase','study','assigned_candidates','attempted_calls','reserved_usd','observed_cost_usd','billing_verified','qualified_families','holdout_accessed','blocker')}|{'reviewer_statuses':[{'model':x['model'],'status':x['status'],'http_status':x.get('http_status'),'review_count':len(x.get('reviews',[]))} for x in r['reviewer_slots']]}))
