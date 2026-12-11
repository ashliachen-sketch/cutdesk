"""Small dependency report, with no account tokens or media paths."""
import importlib.util,os,shutil,sys
from pathlib import Path

def caption_font():
    paths=[os.getenv('CUTDESK_FONT',''),'/System/Library/Fonts/STHeiti Medium.ttc','/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc','/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf']
    for p in paths:
        if p and Path(p).is_file():return p
    raise ValueError('找不到字幕字体；设置 CUTDESK_FONT 指向支持所需语言的字体')

def inspect(data):
    required={x:bool(shutil.which(x)) for x in ('ffmpeg','ffprobe')}
    required['Pillow']=importlib.util.find_spec('PIL') is not None
    return dict(ready=all(required.values()),required=required,python=sys.version.split()[0],optional=dict(codex=bool(shutil.which('codex')),voicePython=Path(os.getenv('CUTDESK_VOICE_PYTHON',str(data/'voice-venv/bin/python'))).exists(),musicPython=Path(os.getenv('CUTDESK_MUSIC_PYTHON',str(data/'music-venv/bin/python'))).exists(),aceConfigured=bool(os.getenv('CUTDESK_ACE_URL'))))
