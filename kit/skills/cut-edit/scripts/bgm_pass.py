#!/usr/bin/env python3
"""브이로그 BGM: 말(자막)이 없는 구간에만 짧게 음악을 흘려 장면을 잇는다. 자막·영상·효과음은 그대로.
사용자 방식(틀): 계속 깔지 않고 말 없는 장면에만, CapCut 음원 볼륨 0.35, 페이드. 음원·형식은 기준 프로젝트의 첫 오디오 조각을 빌린다.
- 구간: 자막 사이 틈이 MIN초(기본 6) 이상인 곳. 앞 말 끝 +0.3초에 시작, 다음 말 시작 +0.8초까지(페이드 아웃이 말 첫머리에 살짝 걸침).
- 엔딩 클립(onlineMaterial)·챕터 영상(remotion/chapters) 위는 뺀다(자체 음악·효과음이 있음).
- 음악은 구간마다 이어지는 위치부터 잘라 써서(누적) 같은 곡의 처음만 반복되지 않게 한다.
- 이미 "BGM" 트랙이 있으면 비우고 다시 채운다(여러 번 돌려도 같다).
- --music <폴더>: 그 폴더의 음원(mp3·wav·m4a·aac)을 구간마다 번갈아 쓴다(같은 곡 반복 방지). 없으면 기준 프로젝트의 음원 하나.
사용법: python -X utf8 bgm_pass.py <프로젝트> [--min 6] [--vol 0.3] [--ref 틀] [--music 폴더] [--dry-run]   (캡컷 종료 필요, 백업 ./캡컷백업)
"""
import copy, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from capcut_lib import Project, require_closed, validate, uid, fmt

a = sys.argv; NAME = a[1]; DRY = '--dry-run' in a
opt = lambda k, d: type(d)(a[a.index(k) + 1]) if k in a else d
MIN, VOL, REF, MDIR = opt('--min', 6.0), opt('--vol', 0.3), opt('--ref', '틀'), opt('--music', '')
US = 1_000_000
if not DRY: require_closed()
p = Project(NAME); d, mats = p.d, p.mats; bi = p.by_id()
total = d['duration']
subs = sorted(p.main_subs()['segments'], key=lambda s: s['target_timerange']['start'])
talk = [(s['target_timerange']['start'], s['target_timerange']['start'] + s['target_timerange']['duration']) for s in subs]
# 음악을 얹지 않을 화면(엔딩·챕터 영상)
skip = []
for s in p.main_video()['segments']:
    path = bi[s['material_id']][1]['path'].replace('\\', '/')
    if '/onlineMaterial/' in path or '/remotion/chapters/' in path:
        skip.append((s['target_timerange']['start'], s['target_timerange']['start'] + s['target_timerange']['duration']))
wins, prev = [], 0
for x, y in talk + [(total, total)]:
    if x - prev >= MIN * US:
        w0, w1 = prev + int(0.3 * US), min(x + int(0.8 * US), total)
        for k0, k1 in skip:  # 엔딩·챕터 영상과 겹치면 그 앞에서 끝낸다
            if k0 < w1 and k1 > w0: w1 = min(w1, k0) if k0 > w0 else w0
        if w1 - w0 >= 3 * US: wins.append((w0, w1))
    prev = max(prev, y)
ref = Project(REF); rbi = ref.by_id()
ra = next(t for t in ref.d['tracks'] if t['type'] == 'audio' and t['segments'])
rseg = ra['segments'][0]; amat0 = rbi[rseg['material_id']][1]
tracks = [(amat0, amat0['duration'])]  # (재료 틀, 길이)
if MDIR:
    fs = sorted(os.path.join(MDIR, f) for f in os.listdir(MDIR) if f.lower().endswith(('.mp3', '.wav', '.m4a', '.aac')))
    if not fs: sys.exit(f'음원 없음: {MDIR}')
    tracks = []
    for f in fs:
        du = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', f], capture_output=True, text=True).stdout.strip())
        m = copy.deepcopy(amat0); m.update(path=os.path.abspath(f).replace(chr(92), '/'), name=os.path.basename(f), duration=int(du * US))
        for k in ('music_id', 'local_material_id', 'source_platform', 'third_resource_id'):
            if k in m: m[k] = 0 if isinstance(m[k], int) else ''
        tracks.append((m, m['duration']))
for m, du in tracks: print(f'음원: {m.get("name", "")} ({fmt(du)})')
print(f'기준 {REF} · 볼륨 {VOL}')
atr = next((t for t in d['tracks'] if t['type'] == 'audio' and t.get('name') == 'BGM'), None)
if atr is None:
    atr = copy.deepcopy(ra); atr['id'] = uid(); atr['name'] = 'BGM'; d['tracks'].append(atr)
atr['segments'] = []
cums = [0] * len(tracks)
for i, (w0, w1) in enumerate(wins):
    dur = w1 - w0; ti = i % len(tracks); tm, MUSIC = tracks[ti]; cum = cums[ti]
    if cum + dur > MUSIC - 2 * US: cum = 0
    am = copy.deepcopy(tm); am['id'] = uid(); mats.setdefault('audios', []).append(am)
    s = copy.deepcopy(rseg)
    s.update(id=uid(), material_id=am['id'], source_timerange={'start': int(cum), 'duration': int(dur)},
             target_timerange={'start': int(w0), 'duration': int(dur)}, volume=VOL, speed=1.0)
    refs = []
    for r in rseg['extra_material_refs']:
        if r not in rbi: continue
        k, x = rbi[r]; x = copy.deepcopy(x); x['id'] = uid()
        if k == 'audio_fades': x['fade_in_duration'] = 800000; x['fade_out_duration'] = min(1500000, dur // 3)
        mats.setdefault(k, []).append(x); refs.append(x['id'])
    s['extra_material_refs'] = refs; atr['segments'].append(s); cums[ti] = cum + dur
    print(f'  BGM {fmt(w0)} ~ {fmt(w1)} ({dur / US:.1f}초) · {tm.get("name", "")}')
print(f'BGM {len(atr["segments"])}구간, 합 {sum(s["target_timerange"]["duration"] for s in atr["segments"]) / US:.1f}초')
if DRY: sys.exit(0)
print('백업:', p.backup('BGM전', os.getcwd()))
p.save()
print('완료:', NAME, '| 검증 오류:', validate(d) or '없음')
