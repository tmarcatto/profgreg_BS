from decimal import Decimal
import unittest

from profissao_em_alta import parse_questions, plan_video, validate_question_bank


class ProfissaoEmAltaTests(unittest.TestCase):
    def test_video_duration_and_lesson_range(self):
        plan = plan_video("4")
        self.assertEqual(plan.target_minutes, Decimal(80))
        self.assertEqual((plan.min_lessons, plan.max_lessons), (8, 16))
        self.assertEqual(plan_video("1,5").target_minutes, Decimal(30))
        for value in ("0", "-1", "NaN", "Infinity", "0.1"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                plan_video(value)

    def test_question_examples_and_missing_explanation_warning(self):
        text = """1. Qual a função?
A) Registrar entradas
B) Calcular salários
Resposta: A
Justificativa: Acompanha os produtos.

2. Verdadeiro ou falso?
A) Verdadeiro
B) Falso
Resposta: A"""
        first, second = parse_questions(text)
        self.assertTrue(first.valid)
        self.assertEqual(first.explanation, "Acompanha os produtos.")
        self.assertTrue(second.valid)
        self.assertTrue(second.warnings)

    def test_invalid_answers_duplicates_and_count(self):
        text = """3. Pergunta?
A) Um
A) Outro
B) Dois
Resposta: C
Resposta: A"""
        question = parse_questions(text)[0]
        self.assertFalse(question.valid)
        self.assertTrue(any("duplicada" in error for error in question.errors))
        self.assertTrue(any("exatamente" in error for error in question.errors))
        self.assertTrue(any("50 questões" in error for error in validate_question_bank(text)))

    def test_complete_bank_and_invalid_answer(self):
        bank = "\n\n".join(f"{n}. Pergunta?\nA) Sim\nB) Não\nResposta: A\nJustificativa: Explicação." for n in range(1, 51))
        self.assertEqual(validate_question_bank(bank), [])
        errors = validate_question_bank(bank.replace("Resposta: A", "Resposta: F", 1))
        self.assertTrue(any("Questão 1:" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
