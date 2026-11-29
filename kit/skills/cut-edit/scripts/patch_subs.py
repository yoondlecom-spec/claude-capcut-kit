#!/usr/bin/env python3
"""본 자막을 부분만 고친다(사용자가 고친 자막은 지킨다): ① 뒤쪽 자막을 일정 시간 당기거나 미루고 ② 자막이 빠진 구간만 새 SRT의 줄로 채운다.
캡컷에서 클립을 옮기거나 자르다 자막이 지워지거나 밀렸을 때 쓴다(2026-11-06 쉽겟). 꾸밈은 지금 첫 자막을 이어받는다.
사용법: python -X utf8 patch_subs.py <프로젝트> <새.srt> --shift-from <초> --delta <초> --fill <시작초> <끝초> [--dry-run]
  --shift-from/--delta : 그 시각 이후에 시작하는 자막을 delta초만큼 옮긴다(음수면 당김)
  --fill a b           : 옮긴 뒤, [a,b) 구간에 자막이 없으면 새 SRT에서 그 구간의 줄을 넣는다
(캡컷 종료 필요, 백업은 ./캡컷백업)
"""
import copy, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from capcut_lib import Project, require_closed, validate, set_text, uid, read_srt, fmt

a_ = sys.argv
NAME, SRT = a_[1], a_[2]; DRY = '--dry-run' in a_
SF = float(a_[a_.index('--shift-from') + 1]) if '--shift-from' in a_ else None
DL = float(a_[a_.index('--delta') + 1]) if '--delta' in a_ else 0.0
FILL = (float(a_[a_.index('--fill') + 1]), float(a_[a_.index('--fill') + 2])) if '--fill' in a_ else None
if not DRY: require_closed()
p = Project(NAME); mats = p.mats; tt = p.main_subs()
segs = sorted(tt['segments'], key=lambda s: s['target_timerange']['start'])
tx = {m['id']: m for m in mats['texts']}
moved = 0
if SF is not None and DL:
    for s in segs:
        if s['target_timerange']['start'] >= SF * 1e6:
            s['target_timerange']['start'] = max(0, s['target_timerange']['start'] + round(DL * 1e6)); moved += 1
added = []
if FILL:
    a, b = FILL
    have = [s for s in segs if a * 1e6 <= s['target_timerange']['start'] < b * 1e6]
    if have: print(f'채울 구간에 이미 자막 {len(have)}줄이 있어 채우지 않습니다')
    else:
        tseg, tmat = segs[0], tx[segs[0]['material_id']]; bi = p.by_id()
        for x, y, t in read_srt(SRT):
            if not (a <= x < b): continue
            y = min(y, b)
            if DRY: added.append(t); continue
            m = copy.deepcopy(tmat); m['id'] = uid(); set_text(m, t); mats['texts'].append(m)
            s = copy.deepcopy(tseg); s.update(id=uid(), material_id=m['id'], target_timerange={'start': round(x * 1e6), 'duration': round((y - x) * 1e6)})
            refs = []
            for r in tseg['extra_material_refs']:
                if r in bi:
                    k, xx = bi[r]; xx = copy.deepcopy(xx); xx['id'] = uid()
                    if k == 'material_animations': xx['animations'] = []
                    mats.setdefault(k, []).append(xx); refs.append(xx['id'])
            s['extra_material_refs'] = refs; tt['segments'].append(s); added.append(t)
print(f'옮긴 자막 {moved}줄({DL:+.2f}초), 채운 자막 {len(added)}줄' + (f' 예: {added[0]} … {added[-1]}' if added else ''))
if DRY: sys.exit(0)
tt['segments'].sort(key=lambda s: s['target_timerange']['start'])
ss = tt['segments']
over = sum(1 for x, y in zip(ss, ss[1:]) if x['target_timerange']['start'] + x['target_timerange']['duration'] > y['target_timerange']['start'] + 1000)
for x, y in zip(ss, ss[1:]):  # 겹치면 앞 자막을 줄인다
    e = x['target_timerange']['start'] + x['target_timerange']['duration']
    if e > y['target_timerange']['start']: x['target_timerange']['duration'] = max(100000, y['target_timerange']['start'] - x['target_timerange']['start'])
print('겹쳐서 줄인 자막', over)
# 백업은 고치기 전 디스크 상태(아직 저장 전)
print('백업:', p.backup('자막부분수정전', os.getcwd()))
p.save()
print('완료:', NAME, '| 검증 오류:', validate(p.d) or '없음')
