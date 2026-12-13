from __future__ import annotations
import base64
import json
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile
from greg_pa_courses import create_intake
from greg_pa_references import add_reference
from greg_pa_production import generate_map, approve_map, generate_lesson_drafts, approve_lesson_text, set_slide_image
from greg_pa_artifacts import generate_decks, approve_deck

PNG = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/a7sAAAAASUVORK5CYII=')

class PAVisualTests(unittest.TestCase):
    def test_visuals_in_presentations_and_handbook(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            create_intake(root,title='Exemplo',idea='Aprender',hours='1',level='basico')
            image=add_reference(root,'exemplo','foto.png',PNG)
            course_map={'aulas':[{'titulo':'A','objetivo':'B','minutos':10},{'titulo':'C','objetivo':'D','minutos':10}]}
            generate_map(root,'exemplo',requester=lambda *a,**k:json.dumps(course_map))
            approve_map(root,'exemplo')
            slide={'titulo':'Etapas','conteudo':'Uma sequência simples','narracao':'Primeiro organize os dados.'}
            slides=[{**slide,'diagrama':['Preparar','Executar','Revisar']},{**slide}]+[slide]*5
            generate_lesson_drafts(root,'exemplo',requester=lambda *a,**k:json.dumps({'slides':slides}))
            set_slide_image(root,'exemplo',1,2,image['sha256'])
            for n in (1,2): approve_lesson_text(root,'exemplo',n)
            with self.assertRaises(ValueError): set_slide_image(root,'exemplo',1,2,'')
            generate_decks(root,'exemplo')
            folder=root/'exemplo'/'presentations'/'lesson_0001'
            with ZipFile(folder/'apresentacao.pptx') as pptx:
                self.assertTrue(any(x.startswith('ppt/media/') for x in pptx.namelist()))
                self.assertIn(b'Preparar',pptx.read('ppt/slides/slide1.xml'))
            approve_deck(root,'exemplo',1)
            approve_deck(root,'exemplo',2)
            self.assertTrue((root/'exemplo'/'apostila.pdf').stat().st_size > 2000)

if __name__ == '__main__': unittest.main()
