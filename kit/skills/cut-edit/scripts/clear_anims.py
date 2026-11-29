#!/usr/bin/env python3
"""영상 트랙 조각에 붙은 인·아웃 애니메이션(페이드 아웃 등)을 지운다. 글자(자막) 애니메이션·효과·색보정은 그대로.
틀 클립을 복제할 때 틀에 있던 "페이드 아웃"(클립 시작 43초 지점)이 모든 클립에 복사돼, 43초보다 긴 클립 중간이 어두워졌다(2026-11-06).
사용법: python -X utf8 clear_anims.py <프로젝트> [--dry-run]   (캡컷 종료 필요, 백업은 ./캡컷백업)
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from capcut_lib import Project, require_closed, validate, fmt

NAME = sys.argv[1]; DRY = '--dry-run' in sys.argv
if not DRY: require_closed()
p = Project(NAME)
ma = {x['id']: x for x in p.mats.get('material_animations', [])}
hit, seen = [], 0
for t in p.d['tracks']:
    if t['type'] != 'video': continue
    for s in t['segments']:
        for r in s['extra_material_refs']:
            if r in ma and ma[r].get('animations'):
                du = s['target_timerange']['duration']
                vis = [a['name'] for a in ma[r]['animations'] if a.get('start', 0) < du]
                hit.append((s, ma[r], vis)); seen += bool(vis)
print(f'애니메이션 붙은 영상 조각 {len(hit)}개, 그중 화면에 보이는 것 {seen}개')
for s, m, vis in hit:
    if vis: print(f'  {fmt(s["target_timerange"]["start"])} {", ".join(vis)}')
if DRY or not hit: sys.exit(0)
print('백업:', p.backup('애니메이션제거전', os.getcwd()))
for s, m, vis in hit: m['animations'] = []
p.save()
print('완료:', NAME, '| 검증 오류:', validate(p.d) or '없음')
