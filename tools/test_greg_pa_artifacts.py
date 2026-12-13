from __future__ import annotations
import json
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile
from greg_pa_courses import create_intake
from greg_pa_production import generate_map, approve_map, generate_lesson_drafts, approve_lesson_text
from greg_pa_artifacts import generate_decks, approve_deck, generate_handbook

class PAArtifactsTests(unittest.TestCase):
    def test_presentation_approval_and_handbook(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            create_intake(root,title='Excel',idea='Fórmulas',hours='1',level='basico')
            course_map={'aulas':[{'titulo':'A','objetivo':'B','minutos':10},{'titulo':'C','objetivo':'D','minutos':10}]}
            generate_map(root,'excel',requester=lambda *a,**kw:json.dumps(course_map))
            approve_map(root,'excel')
            slide={'titulo':'Introdução','conteudo':'Primeiro passo','narracao':'Comece com os dados.'}
            generate_lesson_drafts(root,'excel',requester=lambda *a,**kw:json.dumps({'slides':[slide]*7}))
            with self.assertRaisesRegex(ValueError,'todas'):
                generate_decks(root,'excel')
            for n in (1,2): approve_lesson_text(root,'excel',n)
            decks=generate_decks(root,'excel')
            self.assertEqual(len(decks),2)
            folder=root/'excel'/'presentations'/'lesson_0001'
            with ZipFile(folder/'apresentacao.pptx') as archive:
                self.assertEqual(len([x for x in archive.namelist() if x.startswith('ppt/slides/slide') and x.endswith('.xml')]),7)
            self.assertTrue((folder/'apresentacao.pdf').read_bytes().startswith(b'%PDF'))
            with ZipFile(folder/'apresentacao.pptx') as archive:
                self.assertIn('Comece com os dados.'.encode(), archive.read('ppt/notesSlides/notesSlide1.xml'))
            self.assertFalse(approve_deck(root,'excel',1)['handbook_ready'])
            with self.assertRaisesRegex(ValueError,'todas'):
                generate_handbook(root,'excel')
            self.assertTrue(approve_deck(root,'excel',2)['handbook_ready'])
            self.assertTrue((root/'excel'/'apostila.pdf').read_bytes().startswith(b'%PDF'))
            self.assertTrue(generate_handbook(root,'excel'))

if __name__=='__main__': unittest.main()
