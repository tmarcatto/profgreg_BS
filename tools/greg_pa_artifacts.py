"""Render and approve Profissão em Alta presentation drafts and handout."""
from __future__ import annotations

import hashlib
import json
import os
import copy
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from greg_pa_production import approved_texts, course_dir, course_lock, lesson_drafts

ROOT = Path(__file__).resolve().parents[1]


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def renderer(command: str, source: Path, target: Path) -> None:
    bundled = Path.home() / '.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3'
    python = os.environ.get('PROFGREG_RENDER_PYTHON') or (str(bundled) if bundled.exists() else sys.executable)
    try:
        result = subprocess.run([python, str(ROOT / 'tools/greg_pa_renderer.py'), command, str(source), str(target)], capture_output=True, text=True, timeout=180)
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError('Não foi possível executar o gerador de arquivos.') from exc
    if result.returncode:
        detail = result.stderr.strip().splitlines()[-1] if result.stderr.strip() else 'Erro desconhecido.'
        raise ValueError(f'Não foi possível gerar o arquivo: {detail[:300]}')


def attach_image_paths(path: Path, lessons: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Resolve only content-addressed images that belong to this course."""
    enriched = copy.deepcopy(lessons)
    for lesson in enriched:
        for slide in lesson['slides']:
            image_id = slide.get('imagem_id')
            if not image_id:
                continue
            if not isinstance(image_id, str) or not re.fullmatch(r'[0-9a-f]{64}', image_id):
                raise ValueError('Identificador de imagem inválido.')
            folder = path / 'references'
            meta_path = folder / (image_id + '.json')
            source = folder / (image_id + '.source')
            if not meta_path.is_file() or not source.is_file() or json.loads(meta_path.read_text(encoding='utf-8')).get('kind') != 'image' or digest(source) != image_id:
                raise ValueError('Imagem de referência ausente ou alterada.')
            slide['_imagem_caminho'] = str(source)
    return enriched


def generate_decks(root: Path, slug: str) -> list[dict[str, Any]]:
    path = course_dir(root, slug)
    with course_lock(path):
        lessons = attach_image_paths(path, approved_texts(root, slug))
        for lesson in lessons:
            number = int(lesson['numero'])
            folder = path / 'presentations' / f'lesson_{number:04d}'
            if (folder / 'manifest.json').is_file():
                continue
            folder.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=folder) as temp_dir:
                temp = Path(temp_dir)
                source = temp / 'lesson.json'
                source.write_text(json.dumps(lesson, ensure_ascii=False), encoding='utf-8')
                renderer('deck', source, temp)
                pptx, pdf = temp / 'apresentacao.pptx', temp / 'apresentacao.pdf'
                if not pptx.is_file() or not pdf.is_file() or not pptx.read_bytes().startswith(b'PK') or not pdf.read_bytes().startswith(b'%PDF-'):
                    raise ValueError(f'Aula {number}: os arquivos gerados são inválidos.')
                metadata = {'lesson': number, 'status': 'aguardando_aprovacao', 'pptx_sha256': digest(pptx), 'pdf_sha256': digest(pdf)}
                os.replace(pptx, folder / 'apresentacao.pptx')
                os.replace(pdf, folder / 'apresentacao.pdf')
                (temp / 'manifest.json').write_text(json.dumps(metadata, ensure_ascii=False), encoding='utf-8')
                os.replace(temp / 'manifest.json', folder / 'manifest.json')
        return list_decks(root, slug)


def list_decks(root: Path, slug: str) -> list[dict[str, Any]]:
    path = course_dir(root, slug)
    return [json.loads(item.read_text(encoding='utf-8')) for item in sorted((path / 'presentations').glob('lesson_*/manifest.json'))]


def generate_handbook_locked(root: Path, slug: str, path: Path) -> bool:
    lessons = approved_texts(root, slug)
    decks = list_decks(root, slug)
    if {item['lesson'] for item in decks if item.get('status') == 'aprovado'} != {item['numero'] for item in lessons}:
        return False
    for item in decks:
        folder = path / 'presentations' / f"lesson_{item['lesson']:04d}"
        if digest(folder / 'apresentacao.pdf') != item['pdf_sha256'] or digest(folder / 'apresentacao.pptx') != item['pptx_sha256']:
            raise ValueError('Uma apresentação aprovada foi alterada; não é possível gerar a apostila.')
    target = path / 'apostila.pdf'
    if target.exists():
        return True
    intake = json.loads((path / 'intake.json').read_text(encoding='utf-8'))
    with tempfile.TemporaryDirectory(dir=path) as temp_dir:
        temp = Path(temp_dir)
        source = temp / 'source.json'
        source.write_text(json.dumps({'title': intake['title'], 'lessons': attach_image_paths(path, lessons)}, ensure_ascii=False), encoding='utf-8')
        pdf = temp / 'apostila.pdf'
        renderer('handbook', source, pdf)
        if not pdf.is_file() or not pdf.read_bytes().startswith(b'%PDF-'):
            raise ValueError('A apostila gerada é inválida.')
        os.replace(pdf, target)
    return True


def approve_deck(root: Path, slug: str, number: int) -> dict[str, Any]:
    path = course_dir(root, slug)
    if isinstance(number, bool) or not isinstance(number, int) or number < 1:
        raise ValueError('Número de aula inválido.')
    with course_lock(path):
        folder = path / 'presentations' / f'lesson_{number:04d}'
        manifest = folder / 'manifest.json'
        if not manifest.is_file():
            raise ValueError('Gere a apresentação antes de aprová-la.')
        data = json.loads(manifest.read_text(encoding='utf-8'))
        if digest(folder / 'apresentacao.pdf') != data['pdf_sha256'] or digest(folder / 'apresentacao.pptx') != data['pptx_sha256']:
            raise ValueError('A apresentação foi alterada após a geração.')
        data['status'] = 'aprovado'
        temp = folder / 'manifest.tmp'
        temp.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
        os.replace(temp, manifest)
        generated = generate_handbook_locked(root, slug, path)
        return {'presentation': data, 'handbook_ready': generated}


def generate_handbook(root: Path, slug: str) -> bool:
    path = course_dir(root, slug)
    with course_lock(path):
        if not generate_handbook_locked(root, slug, path):
            raise ValueError('Aprove todas as apresentações antes de gerar a apostila.')
        return True
