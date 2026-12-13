"""Fail-closed configuration checks for Profissão em Alta video production.

The selected profile uses the provider default voice for Portuguese.
This module prepares options but does not itself submit or export a video.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any


PROFILE_NAME = 'profissao_em_alta'


def video_readiness(path: Path) -> dict[str, Any]:
    result: dict[str, Any] = {
        'engine': PROFILE_NAME,
        'avatar_requested': 'Billy',
        'avatar_variant_requested': 'light gray',
        'voice_requested': 'padrão do AI Studios',
        'locale': 'pt-BR',
        'ready': False,
        'reasons': [],
    }
    if not path.is_file():
        result['reasons'].append('A configuração independente de vídeo ainda não foi criada.')
        return result
    try:
        config = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        result['reasons'].append('A configuração independente de vídeo é inválida.')
        return result
    if not isinstance(config, dict) or config.get('engine') != PROFILE_NAME:
        result['reasons'].append('A configuração não pertence ao Profissão em Alta.')
        return result
    avatar = config.get('avatar') if isinstance(config.get('avatar'), dict) else {}
    voice = config.get('voice') if isinstance(config.get('voice'), dict) else {}
    if str(avatar.get('name', '')).casefold() != 'billy' or str(avatar.get('variant', '')).casefold() != 'light gray' or not avatar.get('modelId') or avatar.get('variantVerified') is not True:
        result['reasons'].append('O identificador do avatar Billy light gray ainda não foi confirmado.')
    if voice.get('mode') != 'provider_default' or voice.get('locale') != 'pt-BR':
        result['reasons'].append('A voz padrão para português brasileiro não está configurada.')
    if config.get('productionValidated') is not True:
        result['reasons'].append('O teste real com Billy falhou na geração de áudio; a configuração ainda precisa ser validada.')
    result['ready'] = not result['reasons']
    return result


def build_video_options(config: dict[str, Any], template_id: str) -> dict[str, Any]:
    """Prepare the documented Docs-to-Video options, without naming a voice."""
    from greg_aistudios_api import docs_to_video_options
    if config.get('engine') != PROFILE_NAME:
        raise ValueError('Perfil de vídeo inválido.')
    avatar, voice = config.get('avatar') or {}, config.get('voice') or {}
    if avatar.get('name') != 'Billy' or avatar.get('variantVerified') is not True:
        raise ValueError('O avatar Billy não está confirmado.')
    if voice.get('mode') != 'provider_default' or voice.get('locale') != 'pt-BR':
        raise ValueError('A voz padrão em português não está configurada.')
    options = docs_to_video_options(locale='pt', template_id=template_id, model_id=str(avatar.get('modelId') or ''))
    options.update({'objective': 'Ensinar habilidades práticas de maneira clara e objetiva',
                    'audience': 'Estudantes e profissionais brasileiros',
                    'tone': 'didático, informal e acolhedor'})
    return options


def approved_presentation(root: Path, slug: str, number: int) -> Path:
    import hashlib
    from greg_pa_production import course_dir
    from greg_aistudios_api import validate_presentation
    if isinstance(number, bool) or not isinstance(number, int) or number < 1:
        raise ValueError('Número de aula inválido.')
    folder = course_dir(root, slug) / 'presentations' / f'lesson_{number:04d}'
    manifest = folder / 'manifest.json'
    if not manifest.is_file():
        raise ValueError('A apresentação ainda não foi gerada.')
    data = json.loads(manifest.read_text(encoding='utf-8'))
    if data.get('status') != 'aprovado' or data.get('lesson') != number:
        raise ValueError('Aprove a apresentação antes de gerar o vídeo.')
    pptx = validate_presentation(folder / 'apresentacao.pptx')
    if hashlib.sha256(pptx.read_bytes()).hexdigest() != data.get('pptx_sha256'):
        raise ValueError('A apresentação aprovada foi alterada.')
    return pptx


def validate_pa_project(project: dict[str, Any], model_id: str) -> None:
    from greg_aistudios_api import AiStudiosError
    scenes = project.get('scenes')
    if not isinstance(scenes, list) or not scenes:
        raise AiStudiosError('O projeto gerado não contém cenas.')
    def has_avatar(value: Any) -> bool:
        if isinstance(value, dict):
            return any(key in {'ai_name', 'modelId', 'avatarId', 'avatar_id'} and item == model_id for key, item in value.items()) or any(has_avatar(item) for item in value.values())
        if isinstance(value, list):
            return any(has_avatar(item) for item in value)
        return False
    if not has_avatar(scenes):
        raise AiStudiosError('Não foi possível confirmar o avatar Billy no projeto gerado.')



def pa_transport(method: str, url: str, headers: dict[str, str], body: bytes | None) -> Any:
    """Report the known provider validation error without exposing request data."""
    import urllib.request
    import urllib.error
    from greg_aistudios_api import AiStudiosError
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=body, headers=headers, method=method), timeout=60) as response:
            payload = response.read().decode('utf-8')
    except urllib.error.HTTPError as error:
        try:
            data = json.loads(error.read().decode('utf-8'))
            problem = data.get('error') or {}
            detail = str(problem.get('msg') or problem.get('message') or '') if isinstance(problem, dict) else ''
        except (ValueError, UnicodeError, AttributeError):
            detail = ''
        if 'MultipleAudioRenewParam' in detail and 'background_id' in detail:
            raise AiStudiosError('AI Studios rejeitou o áudio: background_id do avatar ausente no processamento do serviço.') from error
        raise AiStudiosError(f'AI Studios retornou HTTP {error.code}.') from error
    except urllib.error.URLError as error:
        raise AiStudiosError('Não foi possível conectar ao AI Studios.') from error
    try:
        data = json.loads(payload)
    except ValueError as error:
        raise AiStudiosError('AI Studios retornou uma resposta inválida.') from error
    if not isinstance(data, (dict, list)) or (isinstance(data, dict) and data.get('success') is False):
        raise AiStudiosError('AI Studios rejeitou a solicitação.')
    return data


def run_pa_video(root: Path, slug: str, number: int, *, client: Any = None) -> dict[str, Any]:
    """Generate one approved presentation. Resume known projects without duplication."""
    import fcntl
    import hashlib
    import os
    from greg_pa_production import course_dir
    from greg_aistudios_api import AiStudiosClient, AiStudiosCredentials, AiStudiosError
    from greg_aistudios_pilot import wait_for_creation, wait_for_export, write_json, utc_now
    from greg_model_router import load_env_file
    repo = Path(__file__).resolve().parents[1]
    course = course_dir(root, slug)
    video_dir = course / 'video_generator'
    video_dir.mkdir(exist_ok=True)
    state_path = video_dir / f'lesson_{number:04d}.json'
    lock_path = video_dir / f'lesson_{number:04d}.lock'
    with lock_path.open('a+') as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        source = approved_presentation(root, slug, number)
        source_hash = hashlib.sha256(source.read_bytes()).hexdigest()
        config = json.loads((repo / 'workspace/config/aistudios-profissao-em-alta.json').read_text())
        template = json.loads((repo / 'workspace/config/aistudios.json').read_text())
        options = build_video_options(config, str(template['template']['id']))
        state = json.loads(state_path.read_text()) if state_path.is_file() else {}
        if state and state.get('sourceSha256') != source_hash:
            raise ValueError('A apresentação mudou; a versão anterior do vídeo precisa ser preservada e revisada.')
        if state.get('status') == 'video_ready':
            return state
        if state.get('status') == 'creating_project' and not state.get('projectId'):
            raise ValueError('A criação anterior pode ter sido enviada; verifique o projeto remoto antes de tentar novamente.')
        if not state:
            state = {'status':'starting','sourceSha256':source_hash,'lesson':number,'locale':'pt', 'updatedAt':utc_now()}
            write_json(state_path, state)
        if client is None:
            load_env_file(repo / '.env.local')
            client = AiStudiosClient(AiStudiosCredentials.from_environment(), transport=pa_transport)
        try:
            project_id = str(state.get('projectId') or '')
            if not project_id:
                state.update(status='uploading', updatedAt=utc_now()); write_json(state_path, state)
                uploaded = client.upload_presentation(source)
                state.update(status='creating_project', updatedAt=utc_now()); write_json(state_path, state)
                response = client._json_request('POST','/api/odin/v3/automation/docs-to-video',payload={'files':[uploaded],'options':options})
                data = client._data(response)
                project_id = str(data.get('projectId') or '') if isinstance(data, dict) else ''
                if not project_id:
                    raise AiStudiosError('A API não retornou o identificador do projeto; verificação manual necessária.')
                state.update(status='generating_transcripts',projectId=project_id,updatedAt=utc_now()); write_json(state_path,state)
            if int(state.get('creationProgress') or 0) < 100 or str(state.get('creationState') or '').lower() not in {'finish', 'finished', 'complete', 'completed'}:
                wait_for_creation(client, project_id, state, state_path)
            validate_pa_project(client.project(project_id), str(options['model']))
            # Export is attempted only once when the response is uncertain.
            export_id = str(state.get('exportId') or '')
            if state.get('status') == 'exporting_request' and not export_id:
                raise AiStudiosError('A exportação anterior pode ter sido enviada; verificação manual necessária.')
            if not export_id:
                state.update(status='exporting_request',updatedAt=utc_now()); write_json(state_path,state)
                export_id = client.export_project(project_id, workspace_id=str(template['workspace']['id']))
                state.update(status='exporting',exportId=export_id,updatedAt=utc_now()); write_json(state_path,state)
            url = wait_for_export(client, export_id, state, state_path)
            state.update(status='video_ready',downloadUrl=url,updatedAt=utc_now(),errorSummary=''); write_json(state_path,state)
            return state
        except Exception as error:
            # Preserve uncertain states so a retry cannot create duplicate projects or exports.
            if state.get('status') not in {'creating_project','exporting_request'}:
                state['status'] = 'needs_attention'
            state['errorSummary'] = str(error)[:240]
            state['updatedAt'] = utc_now(); write_json(state_path,state)
            raise


def main() -> int:
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--course', required=True)
    parser.add_argument('--lesson', type=int, required=True)
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[1]
    try:
        state = run_pa_video(repo / 'runs/_profissao_em_alta', args.course, args.lesson)
    except Exception as error:
        print(f'Vídeo interrompido: {error}', file=__import__('sys').stderr)
        return 1
    print(state.get('downloadUrl', ''))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
