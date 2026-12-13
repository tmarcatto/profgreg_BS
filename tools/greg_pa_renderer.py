#!/usr/bin/env python3
"""Render Profissão em Alta presentation and course handout drafts."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from xml.sax.saxutils import escape

from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.dml.color import RGBColor
from reportlab.pdfgen import canvas
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.utils import simpleSplit, ImageReader
from reportlab.graphics.shapes import Drawing, Rect, String, Line
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image


def slide_lines(slide: dict, index: int) -> tuple[list[str], list[str]]:
    title = simpleSplit(slide['titulo'], 'Helvetica-Bold', 24, 620)
    lines = []
    for paragraph in slide['conteudo'].splitlines():
        lines.extend(simpleSplit(paragraph or ' ', 'Helvetica', 21, 620))
    visual = bool(slide.get('diagrama') or slide.get('_imagem_caminho'))
    if len(title) > 2 or len(lines) > (4 if visual else 10) or any(stringWidth(line, 'Helvetica-Bold', 24) > 620 for line in title) or any(stringWidth(line, 'Helvetica', 21) > 620 for line in lines):
        raise ValueError(f'Slide {index}: texto extenso demais para a apresentação; revise o conteúdo.')
    return title, lines


def render_deck(lesson: dict, out: Path) -> None:
    slides = lesson['slides']
    if not 7 <= len(slides) <= 15:
        raise ValueError('A apresentação deve ter de 7 a 15 slides.')
    out.mkdir(parents=True, exist_ok=True)
    deck = Presentation()
    deck.slide_width, deck.slide_height = Inches(13.333), Inches(7.5)
    pdf = canvas.Canvas(str(out / 'apresentacao.pdf'), pagesize=(960, 540))
    for i, data in enumerate(slides, 1):
        title, content = slide_lines(data, i)
        slide = deck.slides.add_slide(deck.slide_layouts[6])
        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = RGBColor.from_string('F7F8FA')
        for text, left, top, width, height, size, bold, color in [
            ('PROFISSÃO EM ALTA', .7, .35, 5, .3, 11, True, '2D7181'),
            ('\n'.join(title), .7, 1.1, 9.5, 1.0, 24, True, '1B2B3C'),
            ('\n'.join(content), .7, 2.45, 10, 3.7, 21, False, '24384A'),
            ('ESPAÇO PARA LOGO DA INSTITUIÇÃO', 9.4, .35, 3.2, .3, 9, False, '687788'),
            (f'{i:02d} / {len(slides):02d}', 11.5, 6.85, 1.1, .3, 10, False, '687788'),
        ]:
            frame = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height)).text_frame
            frame.word_wrap = True
            frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
            frame.text = text
            for para in frame.paragraphs:
                para.font.name = 'Arial'; para.font.size = Pt(size); para.font.bold = bold
                para.font.color.rgb = RGBColor.from_string(color)
        diagram = data.get('diagrama') or []
        image_path = data.get('_imagem_caminho')
        if diagram and image_path:
            raise ValueError(f'Slide {i}: escolha diagrama ou imagem, não ambos.')
        if diagram:
            if not 2 <= len(diagram) <= 4 or any(not isinstance(label, str) or not label.strip() or len(label) > 24 or stringWidth(label, 'Helvetica', 14) > 690 / len(diagram) - 20 for label in diagram):
                raise ValueError(f'Slide {i}: diagrama inválido.')
            box_width = 9.6 / len(diagram)
            for j, label in enumerate(diagram):
                shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(.8 + j * box_width), Inches(4.5), Inches(box_width - .25), Inches(.8))
                shape.fill.solid(); shape.fill.fore_color.rgb = RGBColor.from_string('DDECEF')
                shape.line.fill.background()
                frame = shape.text_frame; frame.clear(); frame.word_wrap = True; frame.vertical_anchor = MSO_ANCHOR.MIDDLE
                frame.paragraphs[0].alignment = PP_ALIGN.CENTER; frame.paragraphs[0].text = label
                frame.paragraphs[0].font.name = 'Arial'; frame.paragraphs[0].font.size = Pt(15); frame.paragraphs[0].font.color.rgb = RGBColor.from_string('1B2B3C')
                if j < len(diagram) - 1:
                    arrow = slide.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(.8 + (j + 1) * box_width - .23), Inches(4.8), Inches(.18), Inches(.18))
                    arrow.fill.solid(); arrow.fill.fore_color.rgb = RGBColor.from_string('2D7181'); arrow.line.fill.background()
        elif image_path:
            reader = ImageReader(image_path); w, h = reader.getSize(); scale = min(500 / w, 160 / h)
            slide.shapes.add_picture(image_path, Inches(.8), Inches(4.25), width=Pt(w * scale), height=Pt(h * scale))
        slide.notes_slide.notes_text_frame.text = data['narracao']
        pdf.setFillColor(colors.HexColor('#F7F8FA')); pdf.rect(0,0,960,540,stroke=0,fill=1)
        pdf.setFillColor(colors.HexColor('#2D7181')); pdf.setFont('Helvetica-Bold',11); pdf.drawString(50,500,'PROFISSÃO EM ALTA')
        pdf.setFillColor(colors.HexColor('#687788')); pdf.setFont('Helvetica',9); pdf.drawRightString(910,500,'ESPAÇO PARA LOGO DA INSTITUIÇÃO')
        pdf.setFillColor(colors.HexColor('#1B2B3C')); pdf.setFont('Helvetica-Bold',24)
        for j, line in enumerate(title): pdf.drawString(50,450-j*30,line)
        pdf.setFillColor(colors.HexColor('#24384A')); pdf.setFont('Helvetica',21)
        for j, line in enumerate(content): pdf.drawString(50,350-j*27,line)
        if diagram:
            box_width = 690 / len(diagram)
            for j, label in enumerate(diagram):
                x = 58 + j * box_width
                pdf.setFillColor(colors.HexColor('#DDECEF')); pdf.roundRect(x, 115, box_width - 12, 58, 8, stroke=0, fill=1)
                pdf.setFillColor(colors.HexColor('#1B2B3C')); pdf.setFont('Helvetica', 14)
                pdf.drawCentredString(x + (box_width - 12) / 2, 138, label)
                if j < len(diagram) - 1:
                    pdf.setStrokeColor(colors.HexColor('#2D7181')); pdf.line(x + box_width - 10, 144, x + box_width - 2, 144)
                    pdf.line(x + box_width - 5, 147, x + box_width - 2, 144); pdf.line(x + box_width - 5, 141, x + box_width - 2, 144)
        elif image_path:
            pdf.drawImage(image_path, 58, 90, width=500, height=160, preserveAspectRatio=True, anchor='sw', mask='auto')
        pdf.setFillColor(colors.HexColor('#687788')); pdf.setFont('Helvetica',10); pdf.drawRightString(910,35,f'{i:02d} / {len(slides):02d}')
        pdf.showPage()
    deck.save(str(out / 'apresentacao.pptx'))
    pdf.save()


def render_handbook(title: str, lessons: list[dict], target: Path) -> None:
    styles = getSampleStyleSheet()
    story = [Paragraph(escape(title), styles['Title']), Spacer(1, 12), Paragraph('Apostila do curso', styles['Heading2']), Spacer(1, 18)]
    for lesson in lessons:
        story.append(Paragraph(f"Aula {lesson['numero']}: {escape(lesson['titulo'])}", styles['Heading1']))
        for slide in lesson['slides']:
            story.append(Paragraph(escape(slide['titulo']), styles['Heading2']))
            diagram = slide.get('diagrama') or []
            image_path = slide.get('_imagem_caminho')
            if diagram:
                drawing = Drawing(470, 68)
                width = 460 / len(diagram)
                for j, label in enumerate(diagram):
                    x = j * width
                    drawing.add(Rect(x, 8, width - 8, 48, rx=6, ry=6, fillColor=colors.HexColor('#DDECEF'), strokeColor=None))
                    drawing.add(String(x + (width - 8) / 2, 27, label, fontName='Helvetica', fontSize=10, textAnchor='middle', fillColor=colors.HexColor('#1B2B3C')))
                    if j < len(diagram) - 1:
                        drawing.add(Line(x + width - 7, 32, x + width - 1, 32, strokeColor=colors.HexColor('#2D7181')))
                        drawing.add(Line(x + width - 4, 35, x + width - 1, 32, strokeColor=colors.HexColor('#2D7181')))
                        drawing.add(Line(x + width - 4, 29, x + width - 1, 32, strokeColor=colors.HexColor('#2D7181')))
                story.append(drawing)
            elif image_path:
                reader = ImageReader(image_path); w, h = reader.getSize(); scale = min(420 / w, 180 / h)
                story.append(Image(image_path, width=w * scale, height=h * scale))
            for para in slide['narracao'].splitlines():
                if para.strip(): story.extend([Paragraph(escape(para), styles['BodyText']), Spacer(1, 8)])
        story.append(Spacer(1, 18))
    SimpleDocTemplate(str(target), pagesize=A4, title=title, leftMargin=55, rightMargin=55, topMargin=50, bottomMargin=50).build(story)


def main() -> int:
    data = json.loads(Path(sys.argv[2]).read_text(encoding='utf-8'))
    if sys.argv[1] == 'deck': render_deck(data, Path(sys.argv[3]))
    elif sys.argv[1] == 'handbook': render_handbook(data['title'], data['lessons'], Path(sys.argv[3]))
    else: raise ValueError('Operação desconhecida.')
    return 0


if __name__ == '__main__': raise SystemExit(main())
