"""Start the team's FastAPI and its loopback-only llama.cpp provider on Windows."""
from argparse import ArgumentParser, BooleanOptionalAction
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
    cli.add_argument('--model-file', type=Path, help='A locally downloaded, verified GGUF; default is the tested Qwen 4B.')
    cli.add_argument('--gpu-layers', type=int, help='GPU layers to offload for a larger model.')
    cli.add_argument('--workspace', type=Path, default=Path('C:/ssafy_workspace/ttalggak'))
    cli.add_argument('--prepare-consult', action=BooleanOptionalAction, default=True,
                     help='Validate synthetic CONSULT and CHANGE inferences before binding FastAPI.')
    cli.add_argument('--repository', type=Path, help='Explicit checkout; defaults to workspace/repository.')
    args = cli.parse_args()
    if not os.getenv('AI_SERVICE_TOKEN', '').strip():
        cli.error('Set AI_SERVICE_TOKEN in the local environment shared by Java and FastAPI.')
    if not 1 <= args.port <= 65535:
        cli.error('Invalid FastAPI port.')
    if args.gpu_layers is not None and (args.backend == 'cpu' or not 0 <= args.gpu_layers <= 1000):
        cli.error('--gpu-layers requires a GPU backend and a value between 0 and 1000.')
    project = (args.repository.resolve(strict=True) if args.repository else args.workspace.resolve(strict=True) / 'repository') / 'project'
    os.environ['SSAFY_AI_RUNTIME_DIR'] = str(args.runtime.resolve(strict=True))
    sys.path.insert(0, str(project / 'ai-preview'))
    from run_ai import MODEL_TOKENS, model_server

    with model_server(args.backend, 'balanced', args.device, context_size=8192, slots=1,
                      model_path=args.model_file, gpu_layers=args.gpu_layers) as (port, meta):
        env = {**os.environ, 'AI_LOCAL_MODEL_PORT': str(port), 'AI_LOCAL_MODEL_TOKEN': MODEL_TOKENS[port]}
        model = args.model_file or Path(meta['model_file'])
        env['AI_MODEL_BUILD'] = model.name + ':' + meta['release']
        if args.prepare_consult:
            readiness = subprocess.run([sys.executable, '-B', str(project / 'scripts' / 'prepare_consult_model.py')],
                                       cwd=project, env=env, check=False)
            if readiness.returncode:
                return readiness.returncode
        return subprocess.call(
            [sys.executable, '-B', '-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1',
             '--port', str(args.port), '--no-access-log'],
            cwd=project / 'ai-service', env=env,
        )


if __name__ == '__main__':
    raise SystemExit(main())
