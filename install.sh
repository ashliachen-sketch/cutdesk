#!/bin/bash
set -euo pipefail
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
if [ "$(uname -s)" != Darwin ]; then
  echo '此安装入口目前支持 macOS。其他平台请参考仓库 README。' >&2; exit 1
fi
if ! command -v git >/dev/null || ! command -v ffmpeg >/dev/null || ! python3 -c 'import sys; assert sys.version_info >= (3,11)' >/dev/null 2>&1; then
  if command -v brew >/dev/null; then
    echo '正在通过 Homebrew 安装 Git、Python 和 FFmpeg…'
    brew install git python ffmpeg
    hash -r
  else
    echo '请先安装 Homebrew，然后运行：brew install git python ffmpeg，再重新运行本安装命令。' >&2
    exit 1
  fi
fi
DEST="${CUTDESK_INSTALL_DIR:-$HOME/Applications/CutDesk}"
if [ -e "$DEST" ]; then
  echo "安装目录已存在：$DEST。为保护现有作品，本脚本不会覆盖；请指定新的 CUTDESK_INSTALL_DIR，或使用原入口。" >&2
  exit 1
fi
mkdir -p "$(dirname "$DEST")"
git clone --depth 1 https://github.com/ashliachen-sketch/cutdesk.git "$DEST"
python3 -m venv "$DEST/.venv"
"$DEST/.venv/bin/python" -m pip install -r "$DEST/requirements.txt"
"$DEST/.venv/bin/python" "$DEST/scripts/doctor.py"
"$DEST/.venv/bin/python" - "$DEST" <<'PY'
from pathlib import Path
import sys,shlex
root=Path(sys.argv[1]);desktop=Path.home()/'Desktop';desktop.mkdir(exist_ok=True)
launcher=desktop/'CutDesk 剪辑画布.command'
if launcher.exists():launcher=desktop/'CutDesk 剪辑画布-新安装.command'
if launcher.exists():raise SystemExit('桌面入口已存在，请手动运行 scripts/start_home.py')
launcher.write_text('#!/bin/bash\nset -e\nexport PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"\n'+shlex.quote(str(root/'.venv/bin/python'))+' '+shlex.quote(str(root/'scripts/start_home.py'))+'\n')
launcher.chmod(0o755)
print('桌面入口：'+str(launcher))
PY
echo '安装完成。AI 归类、建议和剪辑需要另外安装并登录 Codex CLI；音乐模型是可选依赖。'
if [ "${CUTDESK_NO_OPEN:-0}" != 1 ]; then
  "$DEST/.venv/bin/python" "$DEST/scripts/start_home.py"
fi
