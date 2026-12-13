from __future__ import annotations
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from greg_pa_courses import create_intake
from greg_pa_production import generate_map
from greg_pa_references import add_reference, extract_text, list_references


class PAReferencesTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        create_intake(self.root, title='Curso', idea='Prática', hours='1', level='basico')

    def tearDown(self):
        self.tmp.cleanup()

    def test_reference_content_reaches_map_and_duplicate_does_not_overwrite(self):
        item = add_reference(self.root, 'curso', '../manual.txt', 'Conteúdo de referência'.encode())
        self.assertEqual(item['filename'], 'manual.txt')
        with self.assertRaisesRegex(ValueError, 'já foi enviado'):
            add_reference(self.root, 'curso', 'outro.txt', 'Conteúdo de referência'.encode())
        self.assertEqual(len(list_references(self.root, 'curso')), 1)
        captured = []
        def requester(slug, role, prompt, **kwargs):
            captured.append(prompt)
            return json.dumps({'aulas': [{'titulo': 'A', 'objetivo': 'B', 'minutos': 10}, {'titulo': 'C', 'objetivo': 'D', 'minutos': 10}]})
        generate_map(self.root, 'curso', requester=requester)
        self.assertIn('Conteúdo de referência', captured[0])
        with self.assertRaisesRegex(ValueError, 'antes de gerar'):
            add_reference(self.root, 'curso', 'outro.txt', b'Novo material')

    def test_docx_extract_and_reject_empty_or_invalid(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w') as z:
            z.writestr('word/document.xml', '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>Texto de exemplo</w:t></w:r></w:p></w:body></w:document>')
        self.assertEqual(extract_text('x.docx', buf.getvalue()), 'Texto de exemplo')
        for filename, data in [('a.txt', b''), ('a.exe', b'exe'), ('a.docx', b'invalido')]:
            with self.subTest(filename=filename), self.assertRaises(ValueError):
                add_reference(self.root, 'curso', filename, data)
        self.assertEqual(list_references(self.root, 'curso'), [])


if __name__ == '__main__': unittest.main()
