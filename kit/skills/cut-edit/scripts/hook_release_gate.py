#!/usr/bin/env python3
"""Claude Code Stop 훅: 캡컷 프로젝트를 바꾼 뒤 출고 검사(release_check.py)에 합격하지 않았으면 멈추지 못하게 한다.

- capcut_lib.Project.save()가 프로젝트를 ~/.claude/cutedit_state/release_pending.json에 "대기"로 올리고,
  release_check.py가 합격하면 내린다. 이 훅은 대기 목록만 읽는다(검사를 직접 돌리지 않아 빠르다).
- 대기 중인 프로젝트가 있으면 종료 코드 2 + 안내(stderr) → Claude가 멈추지 않고 이어서 검사·수정한다.
- 같은 멈춤에서 한 번 막은 뒤(stop_hook_active)에는 놓아 준다(끝없이 막지 않게). 그때 사용자에게 보이는 경고를 남긴다.
- 검사를 일부러 건너뛸 때(사용자가 원할 때만): 아래처럼 대기에서 내린다.
  python -c "import sys;sys.path.insert(0,r'<scripts>');import capcut_lib as c;c.clear_pending('<프로젝트>')"
"""
import json, os, sys, time
GATE = os.path.join(os.path.expanduser('~'), '.claude', 'cutedit_state', 'release_pending.json')
try:
    inp = json.load(sys.stdin)
except Exception:
    inp = {}
try:
    pend = json.load(open(GATE, encoding='utf-8'))
except Exception:
    pend = {}
pend = {k: v for k, v in pend.items() if time.time() - v.get('saved', 0) < 7 * 86400}  # 일주일 지난 것은 무시
if not pend:
    sys.exit(0)
names = ', '.join(pend)
script = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'release_check.py')
if inp.get('stop_hook_active'):
    print(json.dumps({'systemMessage': f'⚠ 출고 검사를 통과하지 않은 캡컷 프로젝트가 있습니다: {names}'}, ensure_ascii=False))
    sys.exit(0)
msg = (f'출고 검사를 통과하지 않은 캡컷 프로젝트가 있습니다: {names}\n'
       + '\n'.join(f'  python -X utf8 "{script}" "{k}" --work "{v.get("work", "")}"' for k, v in pend.items())
       + '\n위 검사를 돌려 FAIL을 고치거나, 지금 넘길 수 없는 이유(사용자 확인 대기 등)를 사용자에게 분명히 알린 뒤 끝낸다. '
         '합격 전에는 "완료"라고 보고하지 않는다.')
sys.stderr.write(msg)
sys.exit(2)
