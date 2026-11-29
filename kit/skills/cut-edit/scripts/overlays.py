#!/usr/bin/env python3
"""정보 카드(투명 배경 .mov)를 새 영상 트랙 "Remotion 카드"에 추가한다. 기존 트랙은 건드리지 않는다.

설정 cards: [["파일.mov", "찾을 자막 문구", 앞당길초], ...]  (파일은 work_dir/remotion/ 기준)
- 시점은 지금 프로젝트의 본 자막에서 문구를 찾아 정한다(후반편집으로 위치가 바뀌어도 맞음).
- 이미 들어간 카드는 건너뛰고, 카드끼리 겹치면 저장하지 않는다.
--remove-dup "문구1,문구2": 카드와 같은 때 같은 내용을 보이던 글자 조각(본 자막 제외)을 지운다.
사용법: python3 overlays.py [cutedit.json] [--dry-run] [--remove-dup ...]   (적용은 캡컷 종료 필요)
"""
import copy, json, os, subprocess, sys
sys.path.insert(0, os.path.dirname(__file__))
from capcut_lib import Project, load_config, require_closed, uid, validate, fmt, nfc

argv, dup_keys = sys.argv[1:], []
if '--remove-dup' in argv:
    i = argv.index('--remove-dup'); dup_keys = argv[i + 1].split(','); del argv[i:i + 2]
DRY = '--dry-run' in argv
args = [a for a in argv if not a.startswith('--')]
cfg = load_config(args[0] if args else None)
p = Project(cfg['project_name'])
mats = p.mats
texts = {x['id']: json.loads(x['content'])['text'] for x in mats['texts']}
main_subs = p.main_subs()
bi = p.by_id()
main = p.main_video()
tmpl_seg = next(s for s in main['segments'] if s.get('speed', 1.0) == 1.0)
tmpl_mat = bi[tmpl_seg['material_id']][1]
track = p.track('video', name='Remotion 카드')
done = {nfc(bi[s['material_id']][1].get('material_name', '')) for s in track['segments']} if track else set()
card_dir = os.path.join(cfg['work_dir'], 'remotion')


def find(key):
    hits = [s['target_timerange']['start'] for s in main_subs['segments'] if key in texts.get(s['material_id'], '')]
    return min(hits) if hits else None


new = []
for name, key, lead in cfg.get('cards', []):
    if nfc(name) in done:
        continue
    t = find(key)
    if t is None:
        print('자막 문구를 못 찾아 건너뜀:', key); continue
    path = os.path.join(card_dir, name)
    j = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height:format=duration',
                                   '-of', 'json', path], capture_output=True, text=True).stdout)
    dur = round(float(j['format']['duration']) * 1e6); start = max(0, t - round(lead * 1e6))
    mat = copy.deepcopy(tmpl_mat)
    mat.update(id=uid(), path=path, material_name=name, duration=dur, width=j['streams'][0]['width'], height=j['streams'][0]['height'], has_audio=False)
    s = copy.deepcopy(tmpl_seg)
    s.update(id=uid(), material_id=mat['id'], volume=0.0, speed=1.0, source_timerange={'start': 0, 'duration': dur},
             target_timerange={'start': start, 'duration': dur}, render_index=2)
    s['clip'] = {'scale': {'x': 1.0, 'y': 1.0}, 'rotation': 0.0, 'transform': {'x': 0.0, 'y': 0.0}, 'flip': {'vertical': False, 'horizontal': False}, 'alpha': 1.0}
    if not DRY:
        mats['videos'].append(mat); s['extra_material_refs'] = p.clone_refs(tmpl_seg)
    new.append(s); print(f'{name}: {fmt(start)}에 {dur / 1e6:.1f}초')

if track:
    track['segments'] = sorted(track['segments'] + new, key=lambda s: s['target_timerange']['start'])
else:
    track = {k: v for k, v in main.items() if k != 'segments'}; track.update(id=uid(), segments=new, name='Remotion 카드')
    last = max(i for i, t in enumerate(p.d['tracks']) if t['type'] == 'video'); p.d['tracks'].insert(last + 1, track)
ss = track['segments']
if any(x['target_timerange']['start'] + x['target_timerange']['duration'] > y['target_timerange']['start'] for x, y in zip(ss, ss[1:])):
    sys.exit('카드끼리 시간이 겹칩니다. 저장하지 않고 중단합니다.')
spans = [(s['target_timerange']['start'], s['target_timerange']['start'] + s['target_timerange']['duration']) for s in ss]
drop = set()
for t in p.d['tracks']:
    if t['type'] != 'text' or t is main_subs:
        continue
    for s in t['segments']:
        a = s['target_timerange']['start']; b = a + s['target_timerange']['duration']
        if any(a < y and b > x for x, y in spans):
            txt = texts.get(s['material_id'], '')
            if any(k and k in txt for k in dup_keys):
                drop.update([s['material_id'], *s['extra_material_refs']]); print('겹치는 글자 지움:', fmt(a), txt)
            else:
                print('카드와 같은 시간 글자(확인):', fmt(a), txt)
    t['segments'] = [s for s in t['segments'] if s['material_id'] not in drop]
if DRY:
    sys.exit(0)
require_closed()
print('백업:', p.backup('카드넣기전', cfg['work_dir']))
for i, t in enumerate(p.d['tracks']):
    for s in t['segments']:
        s['track_render_index'] = i
p.drop_unused(drop); p.save()
print('검증 오류:', validate(p.d) or '없음')
