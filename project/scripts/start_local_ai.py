"""Start the team's FastAPI and its loopback-only llama.cpp provider on Windows."""
from argparse import ArgumentParser
import os
from pathlib import Path
import subprocess
import sys


def main():
    cli = ArgumentParser()
    cli.add_argument('--runtime', type=Path, required=True)
    cli.add_argument('--port', type=int, default=8000)
    cli.add_argument('--backend', choices=('vulkan', 'cpu'), default='vulkan')
    cli.add_argument('--device', default='Vulkan1')
    cli.add_argument('--workspace', type=Path, default=Path('C:/ssafy_workspace/ttalggak'))
    args = cli.parse_args()
    if not os.getenv('AI_SERVICE_TOKEN', '').strip():
        cli.error('Set AI_SERVICE_TOKEN in the local environment shared by Java and FastAPI.')
    if not 1 <= args.port <= 65535:
        cli.error('Invalid FastAPI port.')
    project = args.workspace.resolve(strict=True) / 'repository' / 'project'
    os.environ['SSAFY_AI_RUNTIME_DIR'] = str(args.runtime.resolve(strict=True))
    sys.path.insert(0, str(project / 'ai-preview'))
    from run_ai import MODEL_TOKENS, model_server

    with model_server(args.backend, 'balanced', args.device, context_size=8192, slots=1) as (port, _):
        env = {**os.environ, 'AI_LOCAL_MODEL_PORT': str(port), 'AI_LOCAL_MODEL_TOKEN': MODEL_TOKENS[port]}
        return subprocess.call(
            [sys.executable, '-B', '-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1',
             '--port', str(args.port), '--no-access-log'],
            cwd=project / 'ai-service', env=env,
        )


if __name__ == '__main__':
    raise SystemExit(main())
