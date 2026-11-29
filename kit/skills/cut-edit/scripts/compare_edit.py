#!/usr/bin/env python3
"""내가 만든 편집 계획 ↔ 사용자가 고친 최종 프로젝트 비교 → "무엇을 어떻게 고쳤나"와 취향 프로필.

사용법: python3 compare_edit.py <edit_plan.json> <프로젝트 이름> [--srt 계획자막.srt] [--profile-out profile.json] [--label "영상 종류 메모"]
출력: 삭제·구간변경·추가 클립, 사라진/새로 생긴 자막, 스타일·트랙·효과 변화, 길이·컷 리듬 숫자.
이유는 이 스크립트가 아니라 내가 숫자와 목록을 보고 추정해 사용자에게 확인받는다(추정은 추정이라고 쓴다).
--profile-out: 최종본 통계를 JSON 프로필로 저장한다(다음 영상의 기준 숫자, edit_stats.py --profile).
읽기 전용(프로젝트를 바꾸지 않는다).
"""
import json, os, sys, unicodedata as u
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from capcut_lib import fmt
from edit_stats import summarize

args = sys.argv[1:]
plan_p, name = args[0], args[1]
opt = dict(zip([a for a in args[2:] if a.startswith('--')], [a for a in args[2:] if not a.startswith('--')]))
plan = json.load(open(plan_p, encoding='utf-8'))['clips']
nm = lambda f: u.normalize('NFC', os.path.basename(f))
S = summarize(name)
cur = sorted(S['_foot'] + S['_gfx'], key=lambda r: r['t'])

pos, P = 0.0, []
for c in plan:
    dur = (c['out'] - c['in']) / c.get('speed', 1)
    P.append(dict(f=nm(c['file']), i=c['in'], o=c['out'], t=pos, dur=dur, ch=c.get('chapter'))); pos += dur
byfile = {}
for y in P:
    byfile.setdefault(y['f'], []).append(y)
used = set(); trimmed, extended, moved, added = [], [], [], []
for x in cur:
    cand = [y for y in byfile.get(x['file'], []) if id(y) not in used and abs(y['i'] - x['src']) < 8]
    y = min(cand, key=lambda y: abs(y['i'] - x['src'])) if cand else None
    if not y:
        added.append(x); continue
    used.add(id(y))
    xo = x['src'] + x['src_dur']
    d_in, d_out = x['src'] - y['i'], xo - y['o']
    if abs(d_in) > 0.15 or abs(d_out) > 0.15:
        (trimmed if x['src_dur'] < (y['o'] - y['i']) - 0.15 else extended).append((x, y))
removed = [y for y in P if id(y) not in used]

print(f"## 길이: 계획 {fmt(pos * 1e6)} → 최종 {fmt(S['total_sec'] * 1e6)}  (컷 {len(P)}개 → {len(cur)}개)")
print(f"## 컷 리듬(영상 컷): 평균 {S['clip_avg']}초, 중앙값 {S['clip_median']}초, 범위 {S['clip_min']}~{S['clip_max']}초")
planfoot = [y['dur'] for y in P if not any(y['f'].startswith(g) for g in ('Chapter', 'YsShow', 'YsRoute'))]
if planfoot:
    print(f"   (내 계획의 영상 컷 평균 {sum(planfoot) / len(planfoot):.2f}초)")
print(f"\n## 삭제된 계획 클립 {len(removed)}개 (합 {sum(y['dur'] for y in removed):.0f}초)")
kinds = {}
for y in removed:
    k = 'Chapter' if y['f'].startswith('Chapter') else 'YsShow(슬라이드쇼)' if y['f'].startswith('YsShow') else 'YsRoute(지도)' if y['f'].startswith('YsRoute') else '영상 클립'
    kinds.setdefault(k, []).append(y)
for k, v in kinds.items():
    print(f" - {k} {len(v)}개: " + ', '.join(f"{y['f']}({y['dur']:.0f}s)" for y in v[:8]) + (' …' if len(v) > 8 else ''))
print(f"\n## 줄인 컷 {len(trimmed)}개 / 늘리거나 시작점을 옮긴 컷 {len(extended)}개")
for x, y in trimmed[:6]:
    print(f"   줄임 {x['file']} {y['i']:.1f}-{y['o']:.1f} → {x['src']:.1f}-{x['src'] + x['src_dur']:.1f}")
for x, y in extended[:6]:
    print(f"   늘림/이동 {x['file']} {y['i']:.1f}-{y['o']:.1f} → {x['src']:.1f}-{x['src'] + x['src_dur']:.1f}")
print(f"\n## 새로 들어온 컷 {len(added)}개: " + ', '.join(x['file'] for x in added[:8]))

if '--srt' in opt and os.path.exists(opt['--srt']):
    old = set()
    for b in open(opt['--srt'], encoding='utf-8').read().strip().split('\n\n'):
        l = b.split('\n')
        if len(l) >= 3:
            old.add(' '.join(l[2:]).strip())
    curt = {s['text'] for s in S['_subs']}
    new = [s for s in S['_subs'] if s['text'] not in old]
    gone = [t for t in old if t not in curt]
    print(f"\n## 자막: 계획 {len(old)}개 → 최종 {len(curt)}개. 새로 쓴/고친 {len(new)}개, 사라진/고친 {len(gone)}개")
    for s in new[:25]:
        print(f"   + {fmt(s['t'] * 1e6)} {s['text']}")
    for t in gone[:15]:
        print(f"   - {t}")

print(f"\n## 자막 스타일(최종): {S['sub_style']}")
print(f"## 부가 트랙: {S['side_tracks']}")
print(f"## 컷당 효과 수(얼굴 보정 등): {S['effects_per_clip']}, 챕터 표시 {S['chapters']}개")
print(f"## 자막 {S['subs']}개, 분당 {S['subs_per_min']}개, 평균 {S['sub_chars_avg']}자, 화면 점유 {S['sub_cover']}")

if '--profile-out' in opt:
    prof = {k: v for k, v in S.items() if not k.startswith('_')}
    prof['label'] = opt.get('--label', '')
    prof['plan_total_sec'] = round(pos, 1)
    prof['removed'] = {k: len(v) for k, v in kinds.items()}
    prof['trimmed'] = len(trimmed)
    _dj = os.path.join(os.path.dirname(os.path.abspath(plan_p)), '디자인.json')  # 다음 영상이 같은 디자인을 되풀이하지 않게 기록(release_check 16)
    for _cand in (_dj, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(plan_p))), '디자인.json')):
        if os.path.exists(_cand) and name in json.load(open(_cand, encoding='utf-8')):
            prof['design'] = json.load(open(_cand, encoding='utf-8'))[name]; break
    json.dump(prof, open(opt['--profile-out'], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('\n프로필 저장:', opt['--profile-out'])
