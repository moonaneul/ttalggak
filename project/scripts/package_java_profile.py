"""Compatibility entry point: package the current implementation, not a stale profile-only snapshot."""
from pathlib import Path
import runpy
runpy.run_path(str(Path(__file__).with_name('package_java_latest.py')),run_name='__main__')
