"""GUI entry point for development and installed builds."""
import ctypes
import os
from pathlib import Path
import runpy
import sys
import traceback

if __name__ == '__main__':
    root = Path(__file__).resolve().parent
    os.chdir(root)
    logs = Path(os.environ['LOCALAPPDATA']) / 'HexLab'
    logs.mkdir(exist_ok=True)
    log = logs / 'startup.log'
    if sys.stderr is None:
        sys.stdout = sys.stderr = log.open('a' if log.exists() and log.stat().st_size < 1048576 else 'w', encoding='utf8', buffering=1)
    try:
        runpy.run_path(str(root / 'main.py'), run_name='__main__')
    except Exception:
        traceback.print_exc()
        ctypes.windll.user32.MessageBoxW(None, f'HexLab 启动失败，请查看日志：\n{log}', 'HexLab', 16)
        sys.exit(1)
