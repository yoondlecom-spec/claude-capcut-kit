#!/usr/bin/env python3
"""편집 기술 자산(스킬 폴더 + Remotion 프로젝트)을 git으로 저장하고, 원하면 다른 드라이브에 백업 파일로 복사한다.

저장 대상(각각 독립 git 저장소):
  - 스킬: ~/.claude/skills/cut-edit        (규칙·스크립트·research·profiles·assets)
  - 리모션: ~/remotion-cards               (src·themes·package.json. 큰 파일은 .gitignore로 제외 → 다시 만들 수 있음)

사용법:
  python -X utf8 save_backup.py                         # 바뀐 것만 저장(커밋). 메시지는 자동(날짜)
  python -X utf8 save_backup.py -m "챕터 카드 모션 추가"   # 메시지 지정
  python -X utf8 save_backup.py --mirror "F:\\cut-edit_백업"   # 저장 + 이력 전체를 .bundle 파일로 그 폴더에 복사
  python -X utf8 save_backup.py --status                # 저장 안 된 변경만 보여 준다(아무것도 바꾸지 않음)

--mirror는 날짜가 붙은 새 파일을 만들 뿐 기존 파일을 지우거나 덮어쓰지 않는다(폴더가 없으면 만든다).
복구: 같은 폴더에 있는 .bundle 파일을 `git clone <파일>.bundle <새 폴더>`로 풀면 전체 이력이 나온다. 자세한 방법은 references/backup.md.
"""
import argparse, datetime, os, subprocess, sys

HOME = os.path.expanduser('~')
REPOS = {
    'cut-edit': os.path.join(HOME, '.claude', 'skills', 'cut-edit'),
    'remotion-cards': os.path.join(HOME, 'remotion-cards'),
}
IDENT = ['-c', 'user.name=cut-edit 로컬 백업', '-c', 'user.email=backup@localhost']
TAIL = '\n\nCo-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>'

ap = argparse.ArgumentParser()
ap.add_argument('-m', '--message', default=None)
ap.add_argument('--mirror', default=None, help='백업 파일(.bundle)을 둘 폴더')
ap.add_argument('--status', action='store_true')
A = ap.parse_args()


def git(repo, *args, check=True):
    r = subprocess.run(['git', *IDENT, *args], cwd=repo, capture_output=True, text=True, encoding='utf-8', errors='replace')
    if check and r.returncode:
        sys.exit(f'git {" ".join(args)} 실패({repo}): {r.stderr.strip()[:300]}')
    return r.stdout.strip()


def write_empty_dirs_manifest(repo):
    """git은 빈 폴더를 저장하지 않는다 → 빈 폴더 목록을 파일(.empty_dirs.txt)로 남겨 복구 때 다시 만든다(예: 캡컷 틀 안의 빈 폴더)."""
    skip = {'.git', 'node_modules', '__pycache__'}
    empties = []
    for root, dirs, files in os.walk(repo):
        dirs[:] = [d for d in dirs if d not in skip and not d.startswith('frames_')]
        if not dirs and not files and root != repo:
            empties.append(os.path.relpath(root, repo).replace(os.sep, '/'))
    path = os.path.join(repo, '.empty_dirs.txt')
    new = '\n'.join(sorted(empties)) + ('\n' if empties else '')
    old = open(path, encoding='utf-8').read() if os.path.exists(path) else None
    if new != (old or ''):
        if empties or old is not None:
            open(path, 'w', encoding='utf-8', newline='\n').write(new)


failed = False
for name, repo in REPOS.items():
    if not os.path.isdir(os.path.join(repo, '.git')):
        print(f'[건너뜀] {name}: git 저장소가 아니다({repo}). 처음이면 references/backup.md의 "처음 만들 때" 참고')
        continue
    if not A.status:
        write_empty_dirs_manifest(repo)
    st = git(repo, 'status', '--short')
    n = len([l for l in st.splitlines() if l.strip()])
    if A.status:
        print(f'[{name}] 저장 안 된 변경 {n}개' + (('\n' + '\n'.join('   ' + l for l in st.splitlines()[:15])) if n else ''))
        continue
    if n:
        git(repo, 'add', '-A')
        msg = A.message or f'자동 저장 {datetime.datetime.now():%Y-%m-%d %H:%M} (변경 {n}개)'
        git(repo, 'commit', '-q', '-m', msg + TAIL)
        print(f'[{name}] 저장: {git(repo, "log", "--oneline", "-1")}')
    else:
        print(f'[{name}] 바뀐 것 없음 — 마지막 저장: {git(repo, "log", "--oneline", "-1")}')
    if A.mirror:
        os.makedirs(A.mirror, exist_ok=True)
        out = os.path.join(A.mirror, f'{name}_{datetime.datetime.now():%Y%m%d_%H%M%S}.bundle')
        git(repo, 'bundle', 'create', out, '--all')
        chk = subprocess.run(['git', 'bundle', 'verify', out], cwd=repo, capture_output=True, text=True, encoding='utf-8', errors='replace')
        ok = chk.returncode == 0
        print(f'[{name}] 백업 파일: {out} ({os.path.getsize(out) / 1024:.0f}KB) 검증 {"통과" if ok else "실패: " + chk.stderr.strip()[:200]}')
        failed = failed or not ok

if failed:
    sys.exit(1)
