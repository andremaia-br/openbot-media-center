#!/usr/bin/env python3
"""Teste sintético do evento HTTP opcional, restrito a loopback."""
import http.server
import importlib.util
import json
import threading
import time
from pathlib import Path

capturados = []


class Receptor(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers['Content-Length']))
        capturados.append((self.headers, json.loads(body)))
        self.send_response(204)
        self.end_headers()

    def log_message(self, *_args):
        pass


server = http.server.HTTPServer(('127.0.0.1', 0), Receptor)
thread = threading.Thread(target=server.serve_forever, daemon=True)
thread.start()
time.sleep(0.02)
try:
    spec = importlib.util.spec_from_file_location('videoteca', Path(__file__).with_name('videoteca.py'))
    v = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(v)
    v.REVISAO_EVENTO_URL = f'http://127.0.0.1:{server.server_port}/events'
    v.REVISAO_EVENTO_TOKEN = 'fixture-token'
    rid = '123e4567-e89b-12d3-a456-426614174000'
    assert not v.notificar_conclusao_revisao({'status': 'aberta'}, rid, 'imagem')
    assert not v.notificar_conclusao_revisao({'status': 'aprovada'}, 'fixture-id', 'video')
    assert not capturados
    assert v.notificar_conclusao_revisao({'status': 'aprovada', 'aprovada_em': '2026-01-02T03:04:05-03:00'}, rid, 'imagem')
    headers, payload = capturados[0]
    assert payload == {'version': 1, 'id': rid, 'type': 'review.completed',
                       'occurred_at': '2026-01-02T06:04:05Z', 'outcome': 'approved', 'source': 'image-review'}, payload
    assert headers['Idempotency-Key'] == rid
    assert headers['Authorization'] == 'Bearer fixture-token'
    assert len(payload) == 6 and all(not any(term in key.lower() for term in ('path', 'url', 'media')) for key in payload)
    assert v.notificar_conclusao_revisao({'status': 'rejeitada', 'rejeitada_em': '2026-01-02T07:04:05Z'}, rid, 'video')
    assert capturados[1][1]['outcome'] == 'rejected' and capturados[1][1]['source'] == 'video-review'
    print('ok: evento sintético, headers, não conclusão e payload sem mídia/caminhos')
finally:
    server.shutdown()
    server.server_close()
