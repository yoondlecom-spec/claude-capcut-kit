#!/usr/bin/env python3
"""메인 영상 클립의 원본 구간(source_timerange)을 편집 계획(edit_plan.json)대로 되돌린다. 다른 것(자막·그래픽·사용자가 바꾼 효과)은 그대로.
캡컷이 파일을 못 찾은 채 열렸다가 다시 연결하면 일부 클립의 원본 시작이 0으로 바뀐 적이 있다(2026-11-06 쉽겟) — 그때 쓴다.
클립 순서·개수·길이가 계획과 같을 때만 고친다(사용자가 컷을 바꾼 프로젝트는 건드리지 않고 멈춘다).
사용법: python -X utf8 restore_sources.py <프로젝트> <edit_plan.json> [--dry-run]   (캡컷 종료 필요, 백업은 ./캡컷백업)
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from capcut_lib import Project, require_closed, validate, fmt

NAME, PLAN = sys.argv[1], sys.argv[2]; DRY = '--dry-run' in sys.argv
clips = json.load(open(PLAN, encoding='utf-8'))['clips']
if not DRY: require_closed()
p = Project(NAME)
from capcut_lib import plan_expect
vs = sorted(p.main_video()['segments'], key=lambda s: s['target_timerange']['start'])
fix = []
for i, s in enumerate(vs):
    c, exp = plan_expect(clips, s['target_timerange']['start'])  # 편집 시각으로 계획 클립을 찾는다(줌 등으로 잘라도 맞음)
    if c is None: continue
    if abs(s['source_timerange']['start'] / 1e6 - exp) > 0.1:
        fix.append((i, s, {'in': exp}))
if len(fix) > max(30, len(vs) // 2):
    sys.exit(f'계획과 다른 조각이 {len(fix)}개로 너무 많습니다 — 사용자가 컷을 바꾼 것 같아 고치지 않습니다.')
print(f'원본 시작이 계획과 다른 조각 {len(fix)}개')
for i, s, c in fix[:20]:
    print(f'  {i:3d} {fmt(s["target_timerange"]["start"])}  원본 {s["source_timerange"]["start"] / 1e6:.2f}초 → {c["in"]:.2f}초')
if DRY or not fix: sys.exit(0)
print('백업:', p.backup('원본구간복구전', os.getcwd()))
for i, s, c in fix:
    s['source_timerange']['start'] = round(c['in'] * 1e6)
p.save()
print('완료:', NAME, '| 검증 오류:', validate(p.d) or '없음')
