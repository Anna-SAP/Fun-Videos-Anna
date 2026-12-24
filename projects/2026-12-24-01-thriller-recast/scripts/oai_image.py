#!/usr/bin/env python3
"""Generate or edit one image through the OpenAI Images API.

  oai_image.py MODEL SIZE QUALITY OUT.png PROMPT_FILE [REF.png ...]

With reference images it calls the edits endpoint (the references are sent in the order given).
The session's proxy adds the real credential, so the key sent here is a placeholder.
Appends token usage to <OUT dir>/usage.jsonl so the cost can be tracked.
"""
import base64
import json
import mimetypes
import os
import sys
import urllib.error
import urllib.request
import uuid

model, size, quality, out, prompt_file = sys.argv[1:6]
refs = sys.argv[6:]
prompt = open(prompt_file, encoding='utf-8').read().strip()
key = os.environ.get('OPENAI_API_KEY', 'sk-placeholder')


def post_json(url, body):
    return urllib.request.Request(url, json.dumps(body).encode(), {
        'Authorization': f'Bearer {key}', 'Content-Type': 'application/json'})


def post_multipart(url, fields, files):
    b = uuid.uuid4().hex
    parts = []
    for k, v in fields.items():
        parts.append(f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
    for k, path in files:
        ctype = mimetypes.guess_type(path)[0] or 'image/png'
        head = (f'--{b}\r\nContent-Disposition: form-data; name="{k}"; filename="{os.path.basename(path)}"\r\n'
                f'Content-Type: {ctype}\r\n\r\n')
        parts.append(head.encode() + open(path, 'rb').read() + b'\r\n')
    parts.append(f'--{b}--\r\n'.encode())
    return urllib.request.Request(url, b''.join(parts), {
        'Authorization': f'Bearer {key}', 'Content-Type': f'multipart/form-data; boundary={b}'})


fields = {'model': model, 'prompt': prompt, 'size': size, 'quality': quality}
if refs:
    req = post_multipart('https://api.openai.com/v1/images/edits', fields, [('image[]', p) for p in refs])
else:
    req = post_json('https://api.openai.com/v1/images/generations', fields)
try:
    with urllib.request.urlopen(req, timeout=600) as r:
        d = json.load(r)
except urllib.error.HTTPError as e:
    print('HTTP', e.code, e.read().decode()[:1200])
    sys.exit(1)
open(out, 'wb').write(base64.b64decode(d['data'][0]['b64_json']))
u = d.get('usage') or {}
with open(os.path.join(os.path.dirname(os.path.abspath(out)), 'usage.jsonl'), 'a') as f:
    f.write(json.dumps({'out': os.path.basename(out), 'model': model, 'size': size, 'quality': quality, 'usage': u}) + '\n')
print(os.path.basename(out), json.dumps(u))
