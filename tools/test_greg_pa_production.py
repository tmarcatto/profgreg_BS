from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from greg_pa_courses import create_intake
from greg_pa_production import approve_map, generate_map, read_map, validate_map, generate_lesson_drafts, lesson_drafts, approve_lesson_text, generate_questions, read_questions


class PAMapTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.intake = create_intake(self.root, title='Excel', idea='Fórmulas', hours='1', level='basico')

    def tearDown(self):
        self.temp.cleanup()

    def test_generates_and_approves_valid_map_without_overwriting(self):
        seen = []
        def requester(slug, role, prompt, **kwargs):
            seen.append((slug, role, prompt))
            return json.dumps({'aulas': [{'titulo': 'Começar', 'objetivo': 'Usar planilhas', 'minutos': 10}, {'titulo': 'Praticar', 'objetivo': 'Aplicar fórmulas', 'minutos': 10}]})
        result = generate_map(self.root, 'excel', requester=requester)
        self.assertEqual(result['status'], 'aguardando_aprovacao')
        self.assertEqual(seen[0][0], '_profissao_em_alta/excel')
        self.assertIn('português brasileiro', seen[0][2])
        with self.assertRaises(ValueError):
            generate_map(self.root, 'excel', requester=requester)
        self.assertEqual(len(seen), 1)
        self.assertEqual(approve_map(self.root, 'excel')['status'], 'aprovado')
        self.assertEqual(read_map(self.root, 'excel')['status'], 'aprovado')

    def test_wrong_total_and_length_are_rejected_without_persisting(self):
        bad = {'aulas': [{'titulo': 'A', 'objetivo': 'B', 'minutos': 5}, {'titulo': 'C', 'objetivo': 'D', 'minutos': 5}]}
        with self.assertRaisesRegex(ValueError, 'soma'):
            generate_map(self.root, 'excel', requester=lambda *args, **kwargs: json.dumps(bad))
        self.assertIsNone(read_map(self.root, 'excel'))
        bad['aulas'][0]['minutos'] = 11
        with self.assertRaisesRegex(ValueError, 'duração'):
            validate_map(bad, self.intake)

    def test_lesson_drafts_require_approval_and_resume_after_failure(self):
        with self.assertRaisesRegex(ValueError, 'Aprove'):
            generate_lesson_drafts(self.root, 'excel', requester=lambda *args, **kwargs: '')
        course_map = {'aulas': [{'titulo': 'A', 'objetivo': 'B', 'minutos': 10}, {'titulo': 'C', 'objetivo': 'D', 'minutos': 10}]}
        generate_map(self.root, 'excel', requester=lambda *args, **kwargs: json.dumps(course_map))
        approve_map(self.root, 'excel')
        slide = {'titulo': 'Título', 'conteudo': 'Conteúdo', 'narracao': 'Explicação'}
        calls = []
        def failing(slug, role, prompt, **kwargs):
            calls.append(prompt)
            return json.dumps({'slides': [slide] * (7 if len(calls) == 1 else 3)})
        with self.assertRaisesRegex(ValueError, '7 a 15'):
            generate_lesson_drafts(self.root, 'excel', requester=failing)
        self.assertEqual(len(lesson_drafts(self.root, 'excel')), 1)
        def working(slug, role, prompt, **kwargs):
            calls.append(prompt)
            return json.dumps({'slides': [slide] * 8})
        drafts = generate_lesson_drafts(self.root, 'excel', requester=working)
        self.assertEqual([len(item['slides']) for item in drafts], [7, 8])
        self.assertEqual(len(calls), 3)

    def test_question_bank_requires_all_texts_and_validates_before_saving(self):
        course_map = {'aulas': [{'titulo': 'A', 'objetivo': 'B', 'minutos': 10}, {'titulo': 'C', 'objetivo': 'D', 'minutos': 10}]}
        generate_map(self.root, 'excel', requester=lambda *args, **kwargs: json.dumps(course_map))
        approve_map(self.root, 'excel')
        slide = {'titulo': 'Título', 'conteudo': 'Conteúdo', 'narracao': 'Explicação'}
        generate_lesson_drafts(self.root, 'excel', requester=lambda *args, **kwargs: json.dumps({'slides': [slide] * 7}))
        approve_lesson_text(self.root, 'excel', 1)
        with self.assertRaisesRegex(ValueError, 'todas'):
            generate_questions(self.root, 'excel', requester=lambda *args, **kwargs: '')
        approve_lesson_text(self.root, 'excel', 2)
        with self.assertRaisesRegex(ValueError, 'não passou'):
            generate_questions(self.root, 'excel', requester=lambda *args, **kwargs: 'invalid')
        self.assertIsNone(read_questions(self.root, 'excel'))
        bank = '\n\n'.join(f'{n}. Pergunta?\nA) Sim\nB) Não\nResposta: A\nJustificativa: Explicação.' for n in range(1, 51))
        self.assertEqual(generate_questions(self.root, 'excel', requester=lambda *args, **kwargs: bank).strip(), bank)
        with self.assertRaisesRegex(ValueError, 'já existe'):
            generate_questions(self.root, 'excel', requester=lambda *args, **kwargs: bank)

    def test_approval_without_map_and_unsafe_slug_are_rejected(self):
        with self.assertRaises(ValueError):
            approve_map(self.root, 'excel')
        with self.assertRaises(ValueError):
            read_map(self.root, '../excel')


if __name__ == '__main__':
    unittest.main()
