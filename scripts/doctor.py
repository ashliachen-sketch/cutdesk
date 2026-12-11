"""Report required and optional dependencies without starting the server."""
import json,os,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from diagnostics import inspect
path=Path(os.getenv('CUTDESK_DATA_DIR',str(Path.home()/'Library/Application Support/剪辑工作台')))
result=inspect(path)
print(json.dumps(result,ensure_ascii=False,indent=2))
sys.exit(0 if result['ready'] else 1)
