import json
import tempfile
import unittest
from pathlib import Path
from greg_pa_video import build_video_options, video_readiness, run_pa_video, approved_presentation, validate_pa_project, pa_transport


class PAVideoTests(unittest.TestCase):
    def test_absent_or_buildstak_config_never_enables_export(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'config.json'
            self.assertFalse(video_readiness(path)['ready'])
            path.write_text(json.dumps({'avatar': {'name': 'Gregory'}}))
            self.assertFalse(video_readiness(path)['ready'])

    def test_default_portuguese_voice_and_billy_options(self):
        config = {'engine': 'profissao_em_alta', 'avatar': {'name': 'Billy', 'variant': 'light gray', 'modelId': 'billy-id', 'variantVerified': True}, 'voice': {'mode': 'provider_default', 'locale': 'pt-BR'}}
        options = build_video_options(config, 'template-id')
        self.assertEqual(options['model'], 'billy-id')
        self.assertEqual(options['language'], 'pt')
        self.assertFalse(options['voiceOnly'])
        self.assertNotIn('voice', options)
        self.assertNotIn('construction', options['objective'])
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'config.json'
            path.write_text(json.dumps(config))
            status = video_readiness(path)
            self.assertFalse(status['ready'])
            self.assertEqual(status['voice_requested'], 'padrão do AI Studios')
            self.assertTrue(any('teste real' in reason for reason in status['reasons']))


    def test_reports_provider_background_error_without_request_details(self):
        import io
        from urllib.error import HTTPError
        from unittest.mock import patch
        from greg_aistudios_api import AiStudiosError
        body = json.dumps({'error': {'code': 9999, 'msg': 'MultipleAudioRenewParam scripts.0.background_id missing'}}).encode()
        error = HTTPError('https://example.test', 400, 'bad request', {}, io.BytesIO(body))
        with patch('urllib.request.urlopen', side_effect=error):
            with self.assertRaisesRegex(AiStudiosError, 'background_id'):
                pa_transport('GET', 'https://example.test', {}, None)

    def test_project_requires_billy_and_scenes(self):
        from greg_aistudios_api import AiStudiosError
        with self.assertRaises(AiStudiosError): validate_pa_project({'scenes': []}, 'billy')
        with self.assertRaises(AiStudiosError): validate_pa_project({'scenes': [{'model': 'other'}]}, 'billy')
        validate_pa_project({'scenes': [{'model': {'ai_name': 'billy'}}]}, 'billy')

    def test_uncertain_creation_never_repeats_remote_request(self):
        import hashlib
        class Client:
            def __init__(self): self.calls=0
            def upload_presentation(self, source): return {'uri':'temporary','fileName':'sample.pptx'}
            def _json_request(self, method, path, payload): self.calls+=1; raise RuntimeError('rede interrompida')
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp); course=root/'curso'; course.mkdir(); (course/'intake.json').write_text('{}')
            folder=course/'presentations'/'lesson_0001'; folder.mkdir(parents=True)
            content=b'PK test presentation'; (folder/'apresentacao.pptx').write_bytes(content)
            (folder/'manifest.json').write_text(json.dumps({'lesson':1,'status':'aprovado','pptx_sha256':hashlib.sha256(content).hexdigest()}))
            client=Client()
            with self.assertRaises(RuntimeError): run_pa_video(root,'curso',1,client=client)
            with self.assertRaisesRegex(ValueError,'pode ter sido enviada|pode ter sido enviado'):
                run_pa_video(root,'curso',1,client=client)
            self.assertEqual(client.calls,1)

    def test_video_uses_approved_source_and_resumes_without_duplicate(self):
        import hashlib
        from unittest.mock import patch
        class Client:
            def __init__(self): self.creates = 0; self.exports = 0; self.payload = None
            def upload_presentation(self, source): return {'uri':'temporary','fileName':'sample.pptx'}
            def _json_request(self, method, path, payload): self.creates += 1; self.payload=payload; return {'data':{'projectId':'p1'}}
            def _data(self, response): return response['data']
            def project(self, project_id): return {'scenes':[{'model':{'ai_name':'AG953103185'}}]}
            def export_project(self, project_id, workspace_id): self.exports += 1; return 'e1'
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            folder=root/'curso'; folder.mkdir()
            (folder/'intake.json').write_text('{}')
            deck=folder/'presentations'/'lesson_0001'; deck.mkdir(parents=True)
            content=b'PK test presentation'
            (deck/'apresentacao.pptx').write_bytes(content)
            manifest={'lesson':1,'status':'aprovado','pptx_sha256':hashlib.sha256(content).hexdigest()}
            (deck/'manifest.json').write_text(json.dumps(manifest))
            fake=Client()
            with patch('greg_aistudios_pilot.wait_for_creation') as create, patch('greg_aistudios_pilot.wait_for_export',return_value='https://example.com/video.mp4'):
                result=run_pa_video(root,'curso',1,client=fake)
                self.assertEqual(result['status'],'video_ready')
                self.assertEqual(fake.payload['options']['language'],'pt')
                self.assertEqual(fake.payload['options']['model'],'AG953103185')
                self.assertNotIn('voice',fake.payload['options'])
                self.assertEqual(run_pa_video(root,'curso',1,client=fake)['status'],'video_ready')
                self.assertEqual((fake.creates,fake.exports),(1,1))
            (deck/'apresentacao.pptx').write_bytes(b'changed')
            with self.assertRaises(ValueError): approved_presentation(root,'curso',1)


if __name__ == '__main__': unittest.main()
