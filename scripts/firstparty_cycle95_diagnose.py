"""One-shot routing diagnostic. No scientific prompts, paid calls or privacy relaxation."""
import argparse
import hashlib
import json
import os
import re
from decimal import Decimal, InvalidOperation
from io import BytesIO
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, build_opener, HTTPRedirectHandler

API = 'https://openrouter.ai/api/v1/'
ORIGINAL = ('google/gemma-4-31b-it:free', 'nvidia/nemotron-3-ultra-550b-a55b:free')
ALTERNATIVE_PREFIXES = ('openai/gpt-oss-', 'qwen/qwen', 'mistralai/mistral', 'meta-llama/llama')
NEUTRAL = 'Reply with the single word OK.'


def canonical(x):
    return json.dumps(x, sort_keys=True, ensure_ascii=True, separators=(',', ':'), allow_nan=False)


def zero(pricing):
    try:
        return isinstance(pricing, dict) and {'prompt', 'completion'} <= pricing.keys() and all(Decimal(str(v)) == 0 for v in pricing.values())
    except (InvalidOperation, ValueError, TypeError):
        return False


def eligible_model(m):
    return (isinstance(m.get('id'), str) and m['id'].endswith(':free') and zero(m.get('pricing'))
            and type(m.get('context_length')) is int and m['context_length'] >= 32768
            and 'text' in m.get('architecture', {}).get('output_modalities', []))


def endpoint_view(e):
    return {k:e[k] for k in ('model_id','provider_name','tag','pricing','context_length','max_completion_tokens','status','supported_parameters') if k in e}


def route_candidates(models, zdr):
    selected = []
    for prefix in ALTERNATIVE_PREFIXES:
        ids = sorted(m['id'] for m in models if eligible_model(m) and m['id'].startswith(prefix)
                     and any(e.get('model_id') == m['id'] and zero(e.get('pricing'))
                             and type(e.get('context_length')) is int and e['context_length'] >= 32768
                             and type(e.get('max_completion_tokens')) is int and e['max_completion_tokens'] >= 8192 for e in zdr))
        if ids:
            selected.append(ids[0])
    return selected[:2]


def error_info(status, raw):
    info = {'http_status': status, 'body_sha256': hashlib.sha256(raw).hexdigest(), 'category': 'HTTP_ERROR_OTHER'}
    try:
        err = json.loads(raw).get('error', {})
        message = str(err.get('message', '')).lower()
        step = str(err.get('metadata', {}).get('failed_routing_step', '')).lower()
    except (ValueError, AttributeError, TypeError):
        message = step = ''
    hay = message + ' ' + step
    if status == 401: info['category'] = 'AUTHENTICATION'
    elif status == 402: info['category'] = 'CREDIT_OR_BUDGET'
    elif status == 403: info['category'] = 'ACCESS_DENIED'
    elif status == 429: info['category'] = 'RATE_LIMIT'
    elif any(x in hay for x in ('data policy','data collection','data retention','privacy','zdr')): info['category'] = 'DATA_POLICY_FILTER'
    elif 'max price' in hay or 'pricing' in step: info['category'] = 'PRICE_FILTER'
    elif 'no model' in hay or 'model not found' in hay: info['category'] = 'MODEL_NOT_FOUND'
    elif 'no endpoint' in hay: info['category'] = 'NO_ELIGIBLE_ENDPOINT'
    elif status >= 500: info['category'] = 'UPSTREAM_OR_SERVER'
    elif status == 400: info['category'] = 'BAD_REQUEST'
    return info


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def request(path, key, payload=None):
    req = Request(API + path, data=None if payload is None else canonical(payload).encode(), headers={'Authorization': 'Bearer '+key, 'Content-Type': 'application/json'})
    try:
        with build_opener(NoRedirect()).open(req, timeout=60) as response:
            raw = response.read(8*1024*1024+1)
            if len(raw) > 8*1024*1024: raise ValueError('oversize')
            return {'http_status': response.status, 'data': json.loads(raw)}
    except HTTPError as exc:
        return error_info(exc.code, exc.read(65536))
    except Exception as exc:
        return {'http_status': None, 'category': 'TRANSPORT_OR_INVALID_RESPONSE', 'error_class': type(exc).__name__}


def probe_payload(model, zdr=False):
    provider = {'data_collection':'deny','allow_fallbacks':False,'max_price':{'prompt':0,'completion':0,'request':0}}
    if zdr: provider['zdr'] = True
    return {'model':model,'messages':[{'role':'user','content':NEUTRAL}],'temperature':0,'max_tokens':256,'stream':False,'provider':provider}


def classify_response(model, result):
    if result.get('http_status') != 200: return {k:v for k,v in result.items() if k != 'data'}
    try:
        d = result['data']; usage = d.get('usage', {}); cost = usage.get('cost')
        choice = d['choices'][0]; observed = d['model']; content = choice['message']['content']
        nonzero = cost is not None and Decimal(str(cost)) != 0
        return {'http_status':200,'category':'NONZERO_COST_STOP' if nonzero else ('NEUTRAL_OK' if observed in (model,model.removesuffix(':free')) and isinstance(d.get('id'),str) and d['id'] and choice.get('finish_reason')=='stop' and isinstance(content,str) and content.strip().upper()=='OK' else 'INVALID_NEUTRAL_RECEIPT'), 'observed_model':observed,'provider':d.get('provider'),'response_id':d.get('id'),'reported_cost':cost,'finish_reason':choice.get('finish_reason'),'prompt_tokens':usage.get('prompt_tokens'),'completion_tokens':usage.get('completion_tokens')}
    except (KeyError, IndexError, TypeError, ValueError, AttributeError, InvalidOperation):
        return {'http_status':200,'category':'INVALID_NEUTRAL_RECEIPT'}


def run(output, key, transport=request):
    report={'classification':'NEUTRAL_ROUTING_DIAGNOSTIC_ONLY','scientific_prompts':0,'qualified_families':0,'holdout_accessed':False,'attempted_probes':0,'metadata':{},'probes':[]}
    def save():
        temp=output.with_suffix('.tmp'); temp.write_text(canonical(report)+'\n'); temp.replace(output)
    save()
    if not key: report['blocker']='NO_SECRET'; save(); return report
    model_res=transport('models',key); zdr_res=transport('endpoints/zdr',key)
    for name,res in [('models',model_res),('zdr',zdr_res)]: report['metadata'][name]={k:v for k,v in res.items() if k!='data'}
    if model_res.get('http_status')!=200: report['blocker']='MODEL_QUOTE_UNAVAILABLE'; save(); return report
    try: models=model_res['data']['data']; assert isinstance(models,list)
    except (KeyError,TypeError,AssertionError): report['blocker']='MODEL_SCHEMA_INVALID'; save(); return report
    zdr=zdr_res.get('data',{}).get('data',[]) if zdr_res.get('http_status')==200 else []
    if not isinstance(zdr,list): zdr=[]
    report['metadata']['zdr']['endpoint_count']=len(zdr)
    quotes={m['id']:m for m in models if isinstance(m,dict) and isinstance(m.get('id'),str)}
    for model in ORIGINAL:
        res=transport('models/'+model+'/endpoints',key)
        details=res.get('data',{}).get('data',{}) if res.get('http_status')==200 else {}
        report['metadata'][model]={'status':{k:v for k,v in res.items() if k!='data'},'reported_id':details.get('id'),'endpoints':[endpoint_view(e) for e in details.get('endpoints',[])], 'model_quote':quotes.get(model,{}).get('pricing'),'exact_free_zdr_endpoints':[endpoint_view(e) for e in zdr if e.get('model_id')==model and zero(e.get('pricing'))]}
    alternatives=route_candidates(list(quotes.values()),zdr)
    report['alternative_candidates']=alternatives
    report['alternative_evidence']={m:[endpoint_view(e) for e in zdr if e.get('model_id')==m and zero(e.get('pricing'))] for m in alternatives}
    save()
    for model in (*ORIGINAL,*alternatives):
        if not eligible_model(quotes.get(model,{})):
            report['probes'].append({'model':model,'category':'SKIPPED_FREE_QUOTE_OR_CAPACITY_NOT_VERIFIED'}); save(); continue
        payload=probe_payload(model,model in alternatives)
        row={'model':model,'payload':payload,'category':'RESERVED'}; report['probes'].append(row); report['attempted_probes']+=1; save()
        row.update(classify_response(model,transport('chat/completions',key,payload)))
        save()
        if row['category'] in ('AUTHENTICATION','CREDIT_OR_BUDGET','ACCESS_DENIED','RATE_LIMIT','NONZERO_COST_STOP'): break
    return report


def self_test():
    good={'prompt':'0','completion':'0'}
    assert zero(good)
    assert not zero({'prompt':'0'})
    assert not zero({'prompt':'0','completion':'0.01'})
    assert not zero({'prompt':'0','completion':'oops'})
    assert error_info(404,b'{"error":{"message":"No endpoints found matching your data policy"}}')['category']=='DATA_POLICY_FILTER'
    assert error_info(429,b'{}')['category']=='RATE_LIMIT'
    assert error_info(404,b'{"error":{"metadata":{"failed_routing_step":"Filter by Max Price"}}}')['category']=='PRICE_FILTER'
    p=probe_payload(ORIGINAL[0]); assert p['provider']['data_collection']=='deny' and p['provider']['allow_fallbacks'] is False and p['messages'][0]['content']==NEUTRAL
    q={'id':'openai/gpt-oss-20b:free','pricing':good,'context_length':32768,'architecture':{'output_modalities':['text']}}
    e={'model_id':q['id'],'pricing':good,'context_length':32768,'max_completion_tokens':8192}
    assert route_candidates([q],[e])==[q['id']]
    assert route_candidates([q],[{**e,'pricing':{'prompt':'1','completion':'0'}}])==[]
    assert route_candidates([q],[{**e,'model_id':q['id'].removesuffix(':free')}])==[]
    r={'http_status':200,'data':{'id':'test','model':ORIGINAL[0],'usage':{'cost':0},'choices':[{'finish_reason':'stop','message':{'content':'OK'}}]}}
    assert classify_response(ORIGINAL[0],r)['category']=='NEUTRAL_OK'
    r['data']['usage']['cost']=0.001; assert classify_response(ORIGINAL[0],r)['category']=='NONZERO_COST_STOP'
    print(canonical({'self_test':'PASS','controls':13,'network_calls':0}))


if __name__=='__main__':
    a=argparse.ArgumentParser(); a.add_argument('--self-test',action='store_true'); a.add_argument('--output',type=Path); args=a.parse_args()
    if args.self_test: self_test()
    else:
        if os.getenv('CYCLE95_DIAGNOSTIC_AUTHORIZED')!='1' or not args.output or args.output.exists(): raise SystemExit('not authorized or invalid output')
        report=run(args.output,os.getenv('OPENROUTER') or os.getenv('OPENROUTER_API_KEY'))
        print(canonical({'attempted_probes':report['attempted_probes'],'probe_results':[{k:v for k,v in r.items() if k!='payload'} for r in report['probes']], 'alternative_candidates':report.get('alternative_candidates',[]),'blocker':report.get('blocker'),'scientific_prompts':0,'qualified_families':0}))
