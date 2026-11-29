#!/usr/bin/env python3
"""나레이션 트랙 추가(작업 폴더에서 실행, 백업은 ./캡컷백업): python3 add_narration.py <프로젝트> <durations.json> <id=시작초,...>  (캡컷 종료 필요, 백업 후 다른 트랙은 건드리지 않는다)"""
import copy, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from capcut_lib import Project, require_closed, validate, uid, fmt
NAME, DUR, POS = sys.argv[1], sys.argv[2], sys.argv[3]
require_closed()
p = Project(NAME); bk = p.backup('나레이션전', os.getcwd()); print('백업:', bk)
d, mats = p.d, p.mats
lines = {x['id']: x for x in json.load(open(DUR, encoding='utf-8'))}
pos = {k: float(v) for k, v in (a.split('=') for a in POS.split(','))}
ref = Project(os.environ.get('CUTEDIT_AUDIO_REF', '틀')); rbi = ref.by_id()  # 오디오 재료 구조를 빌려 올 프로젝트
ra = next(t for t in ref.d['tracks'] if t['type'] == 'audio'); rseg = ra['segments'][0]
amat0 = copy.deepcopy(rbi[rseg['material_id']][1])
track = copy.deepcopy(ra); track['id'] = uid(); track['segments'] = []; track['name'] = '나레이션'
for k, t0 in pos.items():
    L = lines[k]; dur = round(L['sec'] * 1e6)
    am = copy.deepcopy(amat0)
    am.update(id=uid(), path=L['file'], name=os.path.basename(L['file']), type='extract_music', duration=dur, music_id='',
              category_name='', source_platform=0, local_material_id=uid(), check_flag=1)
    mats.setdefault('audios', []).append(am)
    s = copy.deepcopy(rseg)
    s.update(id=uid(), material_id=am['id'], source_timerange={'start': 0, 'duration': dur},
             target_timerange={'start': round(t0 * 1e6), 'duration': dur}, volume=1.0, speed=1.0)
    refs = []
    for r in rseg['extra_material_refs']:
        kk, x = rbi[r]; x = copy.deepcopy(x); x['id'] = uid()
        if kk == 'audio_fades':
            x['fade_in_duration'] = 100000; x['fade_out_duration'] = 200000
        mats.setdefault(kk, []).append(x); refs.append(x['id'])
    s['extra_material_refs'] = refs
    track['segments'].append(s)
    print(k, fmt(round(t0 * 1e6)), L['sec'], '초')
d['tracks'].append(track)
for i, t in enumerate(d['tracks']):
    for s in t['segments']:
        s['track_render_index'] = i
p.save()
print('완료 | 검증 오류:', validate(d) or '없음')
