#!/usr/bin/env python3
"""본 자막 트랙만 새 SRT로 바꾼다. 컷·그래픽·색보정·다른 글자 트랙은 그대로. 꾸밈은 지금 첫 자막의 것을 이어받는다.
규칙을 고친 뒤(자막 나누기 등) 이미 넘긴·마무리한 프로젝트의 자막만 다시 맞출 때 쓴다.
SRT는 지금 프로젝트의 실제 클립 배치로 만든 것이어야 한다(편집 계획을 다시 짜면 컷이 바뀌어 시각이 어긋난다).
사용자가 캡컷에서 자막을 고쳤으면 그 수정이 사라지므로, --check로 지금 자막과 원래 SRT를 먼저 비교한다.
사용법: python -X utf8 replace_subs.py <프로젝트> <새.srt> [--check 원래.srt] [--dry-run]   (캡컷 종료 필요, 백업은 ./캡컷백업)
"""
import copy, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from capcut_lib import Project, require_closed, validate, set_text, uid, read_srt, fmt

args = [a for i, a in enumerate(sys.argv[1:], 1) if not a.startswith('--') and sys.argv[i - 1] != '--check']
NAME, SRT = args[0], args[1]; DRY = '--dry-run' in sys.argv
CHECK = sys.argv[sys.argv.index('--check') + 1] if '--check' in sys.argv else None
if not DRY: require_closed()
p = Project(NAME); mats = p.mats
tt = p.main_subs()
segs = sorted(tt['segments'], key=lambda s: s['target_timerange']['start'])
tx = {m['id']: m for m in mats['texts']}
if CHECK:
    cur = [json.loads(tx[s['material_id']]['content'])['text'].strip() for s in segs]
    orig = [t.strip() for _, _, t in read_srt(CHECK)]
    if cur != orig:
        n = sum(1 for a, b in zip(cur, orig) if a != b) + abs(len(cur) - len(orig))
        sys.exit(f'지금 자막이 원래 SRT와 {n}줄 다릅니다 — 캡컷에서 고친 것 같아 바꾸지 않습니다(사용자 확인 필요).')
new = read_srt(SRT)
print(f'본 자막 {len(segs)}줄 → {len(new)}줄')
if DRY: sys.exit(0)
print('백업:', p.backup('자막교체전', os.getcwd()))
tseg, tmat = copy.deepcopy(segs[0]), copy.deepcopy(tx[segs[0]['material_id']])
bi = p.by_id()
old = {r for s in segs for r in [s['material_id'], *s['extra_material_refs']]}
for k, v in mats.items():
    if isinstance(v, list):
        mats[k] = [x for x in v if not (isinstance(x, dict) and x.get('id') in old)]
out = []
for a, b, t in new:
    m = copy.deepcopy(tmat); m['id'] = uid(); set_text(m, t); mats['texts'].append(m)
    s = copy.deepcopy(tseg); s.update(id=uid(), material_id=m['id'], target_timerange={'start': round(a * 1e6), 'duration': round((b - a) * 1e6)})
    refs = []
    for r in tseg['extra_material_refs']:
        if r in bi:
            k, x = bi[r]; x = copy.deepcopy(x); x['id'] = uid()
            if k == 'material_animations': x['animations'] = []
            mats.setdefault(k, []).append(x); refs.append(x['id'])
    s['extra_material_refs'] = refs; out.append(s)
tt['segments'] = out
p.save()
print('완료:', NAME, '| 검증 오류:', validate(p.d) or '없음')
