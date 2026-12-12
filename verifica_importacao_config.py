#!/usr/bin/env python3
"""Exercita importação de revisões slug por processo e config descartáveis."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


repo = Path(__file__).resolve().parent
with tempfile.TemporaryDirectory(prefix='media-center-config-') as tmp:
    root = Path(tmp)
    base = root / 'data'
    video_reviews = root / 'video-reviews'
    image_reviews = root / 'image-reviews'
    projects = root / 'projects'
    personal = root / 'personal-projects'
    site = root / 'site'
    for folder in (base, video_reviews, image_reviews, projects, personal, site):
        folder.mkdir(parents=True, exist_ok=True)

    fixtures = (
        (video_reviews, 'video-review-slug', 'Video fixture', None, '.mp4'),
        (image_reviews, 'image-review-slug', 'Image fixture', 'imagem:', '.png'),
    )
    expected = []
    for folder, rid, title, prefix, extension in fixtures:
        review_dir = folder / rid
        review_dir.mkdir()
        source = root / f'{rid}{extension}'
        source.write_bytes(f'synthetic fixture for {rid}'.encode())
        (review_dir / 'revisao.json').write_text(json.dumps({
            'id': rid, 'titulo': title, 'status': 'aberta',
            'criada': '2026-12-01T12:00:00Z',
            'versoes': [{'n': 1, 'origem': str(source)}],
        }))
        expected.append(((prefix or '') + rid, source.read_bytes()))

    config = root / 'central-config.json'
    config.write_text(json.dumps({
        'base': str(base), 'raizes': [str(projects), str(personal)],
        'revisao': str(video_reviews), 'revisao_imagem': str(image_reviews),
        'site': str(site), 'url': 'https://media.example/',
        'log_limpeza': str(root / 'logs' / 'cleanup.log'),
        'log_movimentos': str(root / 'logs' / 'moves.log'),
    }))
    env = os.environ.copy()
    env['CENTRAL_CONFIG'] = str(config)
    result = subprocess.run(
        [sys.executable, '-I', str(repo / 'videoteca.py'), 'importar'],
        cwd=root, env=env, check=True, capture_output=True, text=True,
    )

    found = {}
    for metadata in projects.rglob('projeto.json'):
        data = json.loads(metadata.read_text())
        for ref in data['revisoes']:
            found[ref] = (metadata.parent, data['titulo'])
    assert set(found) == {ref for ref, _ in expected}, found
    assert not list(personal.rglob('projeto.json'))
    assert all(folder.exists() for folder in (video_reviews, image_reviews, site))
    for ref, contents in expected:
        project, _title = found[ref]
        imported = list((project / 'versoes').glob('*'))
        assert len(imported) == 1 and imported[0].read_bytes() == contents, (ref, imported)
    print('ok: importar via CENTRAL_CONFIG copiou fixtures das revisões slug de vídeo e imagem')
