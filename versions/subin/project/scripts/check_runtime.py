"""Fail closed on unregistered Windows checkouts. No policy changes or model calls."""
import json
import os
from pathlib import Path
import sys
from model_lease import take_model_lease

checkout=Path(__file__).resolve().parents[2]
if sys.platform!='win32':
    raise SystemExit('The shared Windows runner is unavailable. Configure an approved local provider.')
if not os.getenv('SSAFY_AI_RUNTIME_DIR'):
    raise SystemExit('Set SSAFY_AI_RUNTIME_DIR to the verified runtime directory.')
root=Path(os.environ['SSAFY_AI_RUNTIME_DIR']).resolve(strict=True)
settings=json.loads((root/'INSTALL-balanced.json').read_text(encoding='utf-8-sig'))
weights=root/Path(settings['model_file']).relative_to('runtime')
if weights.stat().st_size!=settings['model_bytes']:
    raise SystemExit('Model size differs. Verify the installation and SHA-256 before running.')
try:
    with take_model_lease(checkout=checkout):
        print('Verified checkout and lease. Model file present:', weights.name)
except (ValueError,OSError,RuntimeError) as error:
    raise SystemExit(f'{error} Ask the owner to register only this checkout: {checkout}') from error
