"""Provider-shaped, offline transport contract; no credential lookup or network dispatch."""
import hashlib
import json
from pathlib import Path

MODEL = 'openai/gpt-4.1-mini'


def canonical(x):
    return json.dumps(x, sort_keys=True, separators=(',', ':'), ensure_ascii=True, allow_nan=False)


def digest(x):
    return hashlib.sha256(canonical(x).encode()).hexdigest()


def strict(text):
    def unique(pairs):
        d = {}
        for k, v in pairs:
            if k in d:
                raise ValueError('duplicate key')
            d[k] = v
        return d
    return json.loads(text, object_pairs_hook=unique, parse_constant=lambda _: (_ for _ in ()).throw(ValueError('nonfinite')))


class Session:
    def __init__(self, transport, calls, input_cap, output_cap, ids=None):
        self.transport, self.cap, self.input_cap, self.output_cap = transport, calls, input_cap, output_cap
        self.rows, self.ids = [], ids if ids is not None else set()
        self.reserved_input = self.reserved_output = 0

    def ask(self, packet, output_cap):
        # Conservative UTF-8 byte upper-bound proxy plus framing margin. Not a certified tokenizer.
        text = canonical(packet)
        bound = len(text.encode()) + 64
        if len(self.rows) >= self.cap or self.reserved_input + bound > self.input_cap or self.reserved_output + output_cap > self.output_cap or type(output_cap) is not int or output_cap <= 0:
            raise ValueError('preflight cap')
        payload = {'model': MODEL, 'messages': [{'role': 'user', 'content': text}], 'temperature': 0, 'max_tokens': output_cap, 'stream': False, 'provider': {'allow_fallbacks': False}}
        row = {'request': payload, 'request_sha256': digest(payload), 'input_proxy_reserved': bound, 'output_reserved': output_cap, 'status': 'RESERVED'}
        self.rows.append(row)
        self.reserved_input += bound
        self.reserved_output += output_cap
        try:
            response = self.transport(payload)
            row['response'] = response
            if type(response) is not dict or response.get('model') != MODEL:
                raise ValueError('model or response mismatch')
            rid = response['id']
            if not isinstance(rid, str) or not rid or rid in self.ids:
                raise ValueError('response id')
            self.ids.add(rid)
            choices, usage = response['choices'], response['usage']
            if len(choices) != 1 or choices[0]['finish_reason'] != 'stop':
                raise ValueError('nonterminal')
            p, c = usage['prompt_tokens'], usage['completion_tokens']
            if type(p) is not int or type(c) is not int or not 0 <= p <= bound or not 0 <= c <= output_cap:
                raise ValueError('usage mismatch')
            result = choices[0]['message']['content']
            if not isinstance(result, str) or not result.strip():
                raise ValueError('empty content')
            row['status'] = 'OBSERVED'
            return result
        except Exception as exc:
            row.update(status='UNOBSERVED_OR_INVALID', error_class=type(exc).__name__)
            raise ValueError('response unavailable or invalid') from None


def mock(responder, prefix):
    count = 0
    def transport(payload):
        nonlocal count
        count += 1
        packet = strict(payload['messages'][0]['content'])
        content = responder(packet)
        return {'model': MODEL, 'id': f'{prefix}-{count}', 'choices': [{'finish_reason': 'stop', 'message': {'content': content}}], 'usage': {'prompt_tokens': 1, 'completion_tokens': 1}}
    return transport


def save(path, report):
    if path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('x') as out:
            out.write(canonical(report)+'\n')


def self_test():
    p = {'instruction': 'return a value'}
    good = mock(lambda _: '{"answer":1}', 'control')
    session = Session(good, 1, 200, 8)
    assert strict(session.ask(p, 8)) == {'answer': 1}
    for call in (lambda: session.ask(p, 8), lambda: Session(good, 1, 1, 8).ask(p, 8), lambda: Session(good, 1, 200, 1).ask(p, 8)):
        try: call()
        except ValueError: pass
        else: raise AssertionError('cap bypass')
    for field in ('model', 'id', 'choices', 'usage'):
        def invalid(payload, field=field):
            response = good(payload)
            response.pop(field)
            return response
        s = Session(invalid, 1, 200, 8)
        try: s.ask(p, 8)
        except ValueError: assert s.rows[0]['status'] == 'UNOBSERVED_OR_INVALID'
        else: raise AssertionError('bad response accepted')
    s = Session(lambda _: None, 1, 200, 8)
    try: s.ask(p, 8)
    except ValueError: assert len(s.rows) == 1
    else: raise AssertionError('missing response accepted')
    for invalid in ('{"a":1,"a":2}', '{"a":NaN}'):
        try: strict(invalid)
        except ValueError: pass
        else: raise AssertionError('invalid JSON')
    return 11


if __name__ == '__main__':
    print(canonical({'transport_controls': self_test(), 'provider_calls': 0}))
