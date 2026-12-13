"""Isolated intake storage for the Profissão em Alta engine."""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from profissao_em_alta import plan_video


def create_intake(root: Path, *, title: str, idea: str, hours: str, level: str) -> dict:
    title, idea = title.strip(), idea.strip()
    if not title or not idea:
        raise ValueError("Informe o nome e a ideia inicial do curso.")
    if len(title) > 200 or len(idea) > 30000:
        raise ValueError("Nome ou ideia inicial excede o tamanho permitido.")
    if level not in {"basico", "intermediario"}:
        raise ValueError("Selecione um nível válido.")
    plan = plan_video(hours)
    normalized = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode().lower()
    slug = re.sub(r"[^a-z0-9]+", "-", normalized).strip("-")[:80].strip("-")
    if not slug:
        raise ValueError("O nome deve conter letras ou números.")
    data = {"engine": "profissao_em_alta", "slug": slug, "title": title, "idea": idea,
            "level": level, "hours": str(hours), "video_minutes": str(plan.target_minutes),
            "min_lessons": plan.min_lessons, "max_lessons": plan.max_lessons,
            "status": "intake", "question_count": 50}
    root.mkdir(parents=True, exist_ok=True)
    folder = root / slug
    try:
        folder.mkdir()
    except FileExistsError as exc:
        raise ValueError("Já existe um curso com esse nome. Escolha outro nome.") from exc
    (folder / "intake.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return data


def list_intakes(root: Path) -> list[dict]:
    if not root.exists():
        return []
    result = []
    for path in sorted(root.glob("*/intake.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and data.get("engine") == "profissao_em_alta":
                result.append(data)
        except (OSError, ValueError):
            continue
    return result
