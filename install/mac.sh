#!/bin/bash
# 강의 키트 — 맥 기본 도구 준비 후 설치 스크립트 실행.
# 맥 개발자 도구(git 포함)와 Homebrew가 필요하다. Homebrew 설치는 맥 비밀번호를 넣어야 해서 사용자가 터미널에서 직접 한다.
# 사용법: bash install/mac.sh --check   (점검만)   /   bash install/mac.sh --yes   (설치)
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
CHECK=0; for a in "$@"; do [ "$a" = "--check" ] && CHECK=1; done

if ! xcode-select -p >/dev/null 2>&1; then
  echo "❌ 맥 개발자 도구가 없습니다."
  [ $CHECK = 1 ] && exit 0
  echo "   지금 뜨는 설치 창에서 '설치'를 누르고, 끝나면 다시 실행해 주세요(10분 안팎)."
  xcode-select --install || true
  exit 2
fi
echo "✅ 맥 개발자 도구"

for p in /opt/homebrew/bin/brew /usr/local/bin/brew; do [ -x "$p" ] && eval "$("$p" shellenv)"; done
if ! command -v brew >/dev/null 2>&1; then
  echo "❌ Homebrew가 없습니다."
  [ $CHECK = 1 ] && exit 0
  cat <<'EOF'
   Homebrew는 맥 비밀번호가 필요해서 직접 설치해 주셔야 합니다.
   1) 응용 프로그램 → 유틸리티 → '터미널'을 엽니다.
   2) 아래 한 줄을 붙여 넣고 엔터, 맥 로그인 비밀번호를 넣습니다(입력해도 화면에 안 보이는 것이 정상).
      /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
   3) 끝나면 클로드에게 "다 했어"라고 말해 주세요.
EOF
  exit 3
fi
echo "✅ Homebrew"

NEED=""
command -v ffmpeg >/dev/null 2>&1 || NEED="$NEED ffmpeg"
[ -x "$(brew --prefix)/bin/python3" ] || NEED="$NEED python"
command -v cmake >/dev/null 2>&1 || NEED="$NEED cmake"
if [ -n "$NEED" ]; then
  if [ $CHECK = 1 ]; then echo "❌ 설치 예정(brew):$NEED"; else echo "brew install$NEED"; brew install $NEED; fi
else
  echo "✅ ffmpeg·파이썬·cmake"
fi
PY="$(brew --prefix)/bin/python3"
[ -x "$PY" ] || PY="$(command -v python3)"
"$PY" -X utf8 "$HERE/setup.py" "$@"
