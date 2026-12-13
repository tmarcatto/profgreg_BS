"""Rules shared by the Profissão em Alta production workflow.

This module does not start production or change existing BuildStak courses.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation


QUESTION_COUNT = 50
MIN_SLIDES = 7
MAX_SLIDES = 15
MIN_VIDEO_MINUTES = 5
MAX_VIDEO_MINUTES = 10


@dataclass(frozen=True)
class VideoPlan:
    target_minutes: Decimal
    min_lessons: int
    max_lessons: int


def plan_video(hours: str | int | float | Decimal) -> VideoPlan:
    """Return the target video time and feasible range of lesson counts."""
    try:
        duration = Decimal(str(hours).replace(",", "."))
        if not duration.is_finite() or duration <= 0:
            raise ValueError
        minutes = duration * 20
        minimum = math.ceil(minutes / MAX_VIDEO_MINUTES)
        maximum = math.floor(minutes / MIN_VIDEO_MINUTES)
    except (InvalidOperation, ValueError, OverflowError) as exc:
        raise ValueError("A carga horária deve ser um número positivo e finito.") from exc
    if minimum > maximum:
        raise ValueError("A carga horária é insuficiente para uma aula de pelo menos 5 minutos.")
    return VideoPlan(minutes, minimum, maximum)


@dataclass(frozen=True)
class Question:
    number: int
    prompt: str
    options: dict[str, str]
    answer: str | None
    explanation: str | None
    errors: tuple[str, ...]
    warnings: tuple[str, ...]

    @property
    def valid(self) -> bool:
        return not self.errors


_HEADER = re.compile(r"^(\d+)[.)]\s*(.+)$")
_OPTION = re.compile(r"^([A-F])\)\s*(.*)$", re.IGNORECASE)
_ANSWER = re.compile(r"^Resposta\s*:\s*(.*?)\s*$", re.IGNORECASE)
_EXPLANATION = re.compile(r"^Justificativa\s*:\s*(.*?)\s*$", re.IGNORECASE)


def parse_questions(text: str) -> list[Question]:
    """Parse numbered, blank-line-separated question blocks without dropping errors."""
    blocks = re.split(r"\n\s*\n", text.strip().replace("\r\n", "\n")) if text.strip() else []
    questions: list[Question] = []
    seen: set[int] = set()
    for index, block in enumerate(blocks, 1):
        lines = [line.strip() for line in block.splitlines() if line.strip()]
        header = _HEADER.fullmatch(lines[0])
        number = int(header.group(1)) if header else index
        prompt = header.group(2).strip() if header else ""
        errors: list[str] = []
        warnings: list[str] = []
        if not header:
            errors.append("falta um enunciado numerado")
        if number in seen:
            errors.append("número de questão duplicado")
        seen.add(number)
        options: dict[str, str] = {}
        answers: list[str] = []
        explanations: list[str] = []
        for line in lines[1:]:
            option = _OPTION.fullmatch(line)
            answer = _ANSWER.fullmatch(line)
            explanation = _EXPLANATION.fullmatch(line)
            if option:
                letter, content = option.group(1).upper(), option.group(2).strip()
                if letter in options:
                    errors.append(f"alternativa {letter} duplicada")
                if not content:
                    errors.append(f"alternativa {letter} vazia")
                options[letter] = content
            elif answer:
                answers.append(answer.group(1).upper())
            elif explanation:
                explanations.append(explanation.group(1).strip())
            else:
                errors.append(f"linha não reconhecida: {line}")
        if not 2 <= len(options) <= 6:
            errors.append("são necessárias de 2 a 6 alternativas")
        if len(answers) != 1:
            errors.append("é necessária exatamente uma linha Resposta")
        elif answers[0] not in options or len(answers[0]) != 1:
            errors.append("a resposta deve indicar uma alternativa existente")
        if len(explanations) > 1:
            errors.append("há mais de uma linha Justificativa")
        explanation_value = explanations[0] if len(explanations) == 1 else None
        if not explanation_value:
            warnings.append("falta a justificativa recomendada")
        questions.append(Question(number, prompt, options, answers[0] if len(answers) == 1 else None,
                                  explanation_value, tuple(errors), tuple(warnings)))
    return questions


def validate_question_bank(text: str) -> list[str]:
    """Validate a complete bank; missing explanations remain non-blocking warnings."""
    questions = parse_questions(text)
    errors = [f"Questão {q.number}: {error}" for q in questions for error in q.errors]
    if len(questions) != QUESTION_COUNT:
        errors.insert(0, f"O banco deve conter {QUESTION_COUNT} questões; contém {len(questions)}.")
    return errors


def main() -> int:
    import argparse
    from pathlib import Path

    parser = argparse.ArgumentParser(description="Verifica as regras iniciais do Profissão em Alta.")
    commands = parser.add_subparsers(dest="command", required=True)
    planning = commands.add_parser("planejar", help="Calcular duração de vídeo e faixa de aulas.")
    planning.add_argument("horas", help="Carga horária total em horas.")
    validation = commands.add_parser("validar-questoes", help="Validar um banco de questões em texto.")
    validation.add_argument("arquivo", type=Path)
    args = parser.parse_args()
    if args.command == "planejar":
        try:
            plan = plan_video(args.horas)
        except ValueError as exc:
            parser.error(str(exc))
        print(f"Vídeo: {plan.target_minutes} minutos; aulas: {plan.min_lessons} a {plan.max_lessons}.")
        return 0
    try:
        text = args.arquivo.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        parser.error(f"Não foi possível ler o arquivo: {exc}")
    questions = parse_questions(text)
    errors = validate_question_bank(text)
    for question in questions:
        for warning in question.warnings:
            print(f"Aviso — Questão {question.number}: {warning}")
    for error in errors:
        print(f"Erro — {error}")
    if errors:
        return 1
    print(f"Banco válido: {len(questions)} questões.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
