"""Extract and store course reference text in the isolated engine workspace."""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from xml.etree import ElementTree

from greg_pa_production import course_dir, course_lock

MAX_FILE_BYTES = 20 * 1024 * 1024
MAX_TEXT_CHARS = 150_000
MAX_REFERENCES = 20


def extract_text(filename: str, data: bytes) -> str:
    suffix = Path(filename).suffix.lower()
    if suffix in {'.txt', '.md'}:
        try:
            return data.decode('utf-8-sig')
        except UnicodeError as exc:
            raise ValueError('O arquivo de texto deve estar em UTF-8.') from exc
    if suffix == '.docx':
        try:
            with zipfile.ZipFile(__import__('io').BytesIO(data)) as document:
                entry = document.getinfo('word/document.xml')
                if entry.file_size > 10 * 1024 * 1024:
                    raise ValueError('O texto do documento é grande demais.')
                xml = ElementTree.fromstring(document.read(entry))
                return '\n'.join(''.join(p.itertext()) for p in xml.iter('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p'))
        except (KeyError, zipfile.BadZipFile, ElementTree.ParseError) as exc:
            raise ValueError('Não foi possível ler o documento DOCX.') from exc
    if suffix == '.pdf':
        bundled = Path.home() / '.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3'
        python = str(bundled) if bundled.exists() else sys.executable
        script = ('import sys\nfrom pypdf import PdfReader\nr=PdfReader(sys.argv[1])\n'
                  'print("\\n".join((p.extract_text() or "") for p in r.pages))')
        with tempfile.TemporaryDirectory(prefix='pa-pdf-') as temp:
            source = Path(temp) / 'source.pdf'
            source.write_bytes(data)
            try:
                result = subprocess.run([python, '-c', script, str(source)], capture_output=True, text=True, timeout=60, check=True)
            except (OSError, subprocess.SubprocessError) as exc:
                raise ValueError('Não foi possível extrair o texto do PDF; verifique o arquivo e o suporte a PDF do servidor.') from exc
        return result.stdout
    raise ValueError('Use arquivos PDF, DOCX, TXT ou Markdown.')


def list_references(root: Path, slug: str) -> list[dict]:
    path = course_dir(root, slug) / 'references'
    return [json.loads(p.read_text(encoding='utf-8')) for p in sorted(path.glob('*.json'))] if path.exists() else []


def add_reference(root: Path, slug: str, filename: str, data: bytes) -> dict:
    path = course_dir(root, slug)
    name = Path(filename.replace('\\', '/')).name.strip()
    if not name or len(name) > 200 or not data or len(data) > MAX_FILE_BYTES:
        raise ValueError('Escolha um arquivo válido de até 20 MB.')
    suffix = Path(name).suffix.lower()
    is_image = suffix in {'.png', '.jpg', '.jpeg'}
    if is_image and not (data.startswith(b'\x89PNG\r\n\x1a\n') if suffix == '.png' else data.startswith(b'\xff\xd8\xff')):
        raise ValueError('O conteúdo da imagem não corresponde ao formato informado.')
    text = '' if is_image else extract_text(name, data).strip()
    if not text and not is_image:
        raise ValueError('O arquivo não contém texto extraível. PDFs digitalizados precisam passar por OCR antes do envio.')
    if len(text) > MAX_TEXT_CHARS:
        raise ValueError('O texto extraído é grande demais; envie um arquivo menor.')
    digest = hashlib.sha256(data).hexdigest()
    with course_lock(path):
        if (path / 'course_map.json').exists():
            raise ValueError('Envie as referências antes de gerar o mapa deste curso.')
        references = list_references(root, slug)
        if any(item['sha256'] == digest for item in references):
            raise ValueError('Esse arquivo já foi enviado para este curso.')
        if len(references) >= MAX_REFERENCES:
            raise ValueError('Este curso já atingiu o limite de 20 referências.')
        folder = path / 'references'
        folder.mkdir(exist_ok=True)
        meta = {'filename': name, 'sha256': digest, 'size_bytes': len(data), 'text_chars': len(text), 'kind': 'image' if is_image else 'text'}
        (folder / (digest + '.source')).write_bytes(data)
        if not is_image:
            (folder / (digest + '.txt')).write_text(text, encoding='utf-8')
        temp = folder / (digest + '.json.tmp')
        temp.write_text(json.dumps(meta, ensure_ascii=False) + '\n', encoding='utf-8')
        os.replace(temp, folder / (digest + '.json'))
        return meta


def reference_context(root: Path, slug: str, max_chars: int = 30000) -> str:
    path = course_dir(root, slug) / 'references'
    excerpts = []
    remaining = max_chars
    for meta in list_references(root, slug):
        if meta.get('kind') == 'image':
            continue
        text = (path / (meta['sha256'] + '.txt')).read_text(encoding='utf-8')
        available = text[:min(6000, remaining)]
        excerpts.append(f"Arquivo: {meta['filename']}\n{available}")
        remaining -= len(available)
        if remaining <= 0:
            break
    return '\n\n'.join(excerpts) if excerpts else 'Nenhuma referência enviada.'
