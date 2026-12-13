from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from greg_pa_courses import create_intake, list_intakes
from greg_pa_ui import pa_shell


class PACoursesTests(unittest.TestCase):
    def test_course_is_persisted_in_its_own_store_and_cannot_be_overwritten(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / '_profissao_em_alta'
            course = create_intake(root, title='Introdução ao Excel', idea='Fórmulas', hours='4', level='basico')
            self.assertEqual(course['slug'], 'introducao-ao-excel')
            self.assertEqual(course['video_minutes'], '80')
            self.assertEqual((course['min_lessons'], course['max_lessons']), (8, 16))
            self.assertEqual(list_intakes(root), [course])
            with self.assertRaises(ValueError):
                create_intake(root, title='Introdução ao Excel', idea='Outro', hours='2', level='basico')
            self.assertEqual(list_intakes(root), [course])

    def test_invalid_input_does_not_create_course(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for hours, level in [('0', 'basico'), ('2', 'avancado')]:
                with self.assertRaises(ValueError):
                    create_intake(root, title='Teste', idea='Ideia', hours=hours, level=level)
            self.assertEqual(list(root.iterdir()), [])

    def test_interface_shows_actual_availability(self):
        shell = pa_shell()
        self.assertIn('/api/pa/courses', shell)
        self.assertIn('confira o resultado antes de usar', shell)
        self.assertIn('Ambiente BuildStak', shell)


if __name__ == '__main__':
    unittest.main()
