#!/usr/bin/env bash
# Linux x86_64, Python 3.12. All tool code stays outside the assets repository.
set -euo pipefail
root="${EOKBAE_TOOLS:-$HOME/.local/share/eokbae}"
for tool in python3 git ffmpeg ffprobe curl sha256sum; do command -v "$tool" >/dev/null; done
mkdir -p "$root"
cd "$root"
checkout() {
    local name=${1##*/} revision=$2
    if [[ ! -e "$name" ]]; then
        git init -q "$name"
        git -C "$name" remote add origin "https://github.com/$1.git"
        git -C "$name" fetch -q --depth=1 origin "$revision"
        git -C "$name" checkout -q --detach FETCH_HEAD
    fi
    [[ $(git -C "$name" rev-parse HEAD) = "$revision" ]] || {
        echo "Revision mismatch in $name. Set EOKBAE_TOOLS to an empty directory." >&2
        exit 1
    }
}
font() {
    if [[ ! -f "$1" ]]; then
        curl -fsSL --retry 2 "$2" -o "$1.tmp"
        echo "$3  $1.tmp" | sha256sum -c -
        mv "$1.tmp" "$1"
    fi
    echo "$3  $1" | sha256sum -c -
}
checkout Panniantong/Agent-Reach 3bf3f00078d32d023b3ee150906e7cd006312e8a
checkout bradautomates/claude-video 03ceb42f7fa2c4439aca01752118044baabffb8f
checkout Leonxlnx/earshot 613c86743cc912c1dbbbf7a8c54ac472184b5b05
checkout OpenMontageInc/OpenMontage 4daa0566053be270ee6109dee0b0c940bcce7301
font Pretendard-Regular.otf https://raw.githubusercontent.com/orioncactus/pretendard/v1.3.9/packages/pretendard/dist/public/static/Pretendard-Regular.otf 3ffbacde6ab8411f1d2db54bb9b1f0b3ee2a738932033722cf0388c06aed1c93
font Jua.ttf https://raw.githubusercontent.com/google/fonts/main/ofl/jua/Jua-Regular.ttf 769677aef240bfc3b9965f2b50748075bff885e6c6992fc591a3fb268279f898
# Agent Reach pins a different yt-dlp. Keep the standalone downloader isolated.
for env in media venv; do [[ -x "$env/bin/python" ]] || python3 -m venv "$env"; done
media/bin/python -m pip install 'yt-dlp[default]==2026.12.12'
venv/bin/python -m pip install --index-url https://download.pytorch.org/whl/cpu 'torch==2.16.0+cpu'
venv/bin/python -m pip install ./Agent-Reach './earshot[listen]' 'transformers==4.57.6' \
    -r OpenMontage/requirements.txt 'scenedetect==0.6.7.1' 'opencv-python-headless==5.1.0.95'
venv/bin/agent-reach --help >/dev/null
media/bin/yt-dlp --version
venv/bin/earshot --version
venv/bin/python claude-video/skills/watch/scripts/watch.py --help >/dev/null
PYTHONPATH="$PWD/OpenMontage" venv/bin/python -c 'from tools.analysis.video_analyzer import VideoAnalyzer'
echo "Eokbae tools ready in $PWD"
