#!/usr/bin/env python3
"""연출 넣기(user-rules 21): 펀치인 줌 · 전환(디졸브) · 효과음을 캡컷 프로젝트에 넣는다. 자막·그래픽·색보정은 그대로.
형식은 사용자 프로젝트에서 확인한 것만 쓴다: 전환 "혼합"(틀), 로컬 소리 클립(틀). references/capcut-fx.md.

fx.json:
  {"zooms": [{"t0": 249.7, "t1": 253.0, "scale": 1.15, "why": "압력밥솥 수준"}],   # 편집본 초. 그 구간만 조각을 잘라 확대
   "transitions": [45.1, 133.4],                                                # 장 경계(편집본 초) — 앞 조각에 디졸브
   "sfx": [{"file": "F:/.../whoosh.wav", "t": 44.9, "vol": 0.35, "why": "장 전환"}],
   "ref_transition": "틀", "ref_audio": "틀"}
사용법: python -X utf8 fx_pass.py <프로젝트> <fx.json> [--dry-run]   (캡컷 종료 필요, 백업은 ./캡컷백업)
"""
import copy, json, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from capcut_lib import Project, require_closed, validate, uid, fmt, nfc

NAME, FX = sys.argv[1], json.load(open(sys.argv[2], encoding='utf-8')); DRY = '--dry-run' in sys.argv
US = 1_000_000
if not DRY: require_closed()
p = Project(NAME); d, mats = p.d, p.mats
vtr = p.main_video()
log = []


def find(t_us):
    for s in vtr['segments']:
        a = s['target_timerange']['start']; b = a + s['target_timerange']['duration']
        if a <= t_us < b: return s
    return None


def split(s, t_us):
    """조각 s를 t_us에서 둘로 나눈다(뒤쪽 새 조각을 돌려줌). 영상 재료·부속 재료는 복제."""
    a = s['target_timerange']['start']; L = t_us - a
    if L <= 0 or L >= s['target_timerange']['duration']: return None
    sp = s.get('speed', 1.0) or 1.0
    bi = p.by_id()
    n = copy.deepcopy(s); n['id'] = uid()
    m = copy.deepcopy(bi[s['material_id']][1]); m['id'] = uid(); mats['videos'].append(m); n['material_id'] = m['id']
    n['extra_material_refs'] = p.clone_refs(s)
    n['target_timerange'] = {'start': t_us, 'duration': s['target_timerange']['duration'] - L}
    n['source_timerange'] = {'start': s['source_timerange']['start'] + round(L * sp), 'duration': s['source_timerange']['duration'] - round(L * sp)}
    s['target_timerange']['duration'] = L; s['source_timerange']['duration'] = round(L * sp)
    vtr['segments'].append(n); vtr['segments'].sort(key=lambda x: x['target_timerange']['start'])
    return n


# 1) 펀치인 줌: [t0,t1) 구간을 잘라 그 조각만 확대
for z in FX.get('zooms', []):
    t0, t1 = round(z['t0'] * US), round(z['t1'] * US)
    s0 = find(t0)
    if not s0: log.append(f'줌 건너뜀(조각 없음) {z}'); continue
    end0 = s0['target_timerange']['start'] + s0['target_timerange']['duration']
    if end0 - t0 < 0.4 * US and t1 > end0:  # 조각 끝 바로 앞이면 다음 조각에서 시작
        t0 = end0; s0 = find(t0)
        if not s0: log.append(f'줌 건너뜀(조각 없음) {z}'); continue
        end0 = s0['target_timerange']['start'] + s0['target_timerange']['duration']
    if t1 > end0: t1 = end0  # 한 조각 안에서만(장면이 바뀌면 거기서 끝)
    if t1 - t0 < 0.4 * US: log.append(f'줌 건너뜀(너무 짧음) {z}'); continue
    if DRY: log.append(f'줌 {fmt(t0)}~{fmt(t1)} ×{z["scale"]} {z.get("why", "")}'); continue
    mid = split(s0, t0) or s0
    split(mid, t1)
    c = mid.setdefault('clip', {}); sc = z.get('scale', 1.15)
    c['scale'] = {'x': sc, 'y': sc}; c.setdefault('transform', {'x': 0.0, 'y': 0.0})
    if z.get('dx') or z.get('dy'): c['transform'] = {'x': z.get('dx', 0.0), 'y': z.get('dy', 0.0)}
    log.append(f'줌 {fmt(t0)}~{fmt(t1)} ×{sc} {z.get("why", "")}')

# 2) 전환(디졸브): 장 경계에서 앞 조각에 붙인다(겹침 방식)
if FX.get('transitions'):
    ref = Project(FX.get('ref_transition', '틀'))
    tr0 = ref.mats['transitions'][0]
    for t in FX['transitions']:
        t_us = round(t * US)
        segs = sorted(vtr['segments'], key=lambda x: x['target_timerange']['start'])
        prev = next((s for s in segs if abs(s['target_timerange']['start'] + s['target_timerange']['duration'] - t_us) < 0.3 * US), None)
        nxt = next((s for s in segs if abs(s['target_timerange']['start'] - t_us) < 0.3 * US), None)
        if not prev or not nxt or prev['target_timerange']['duration'] < 0.6 * US or nxt['target_timerange']['duration'] < 0.6 * US:  # 디졸브 0.47초
            log.append(f'전환 건너뜀 {t:.2f}초(경계 조각이 없거나 0.6초 미만)'); continue
        if DRY: log.append(f'전환 {fmt(t_us)} {tr0["name"]}'); continue
        x = copy.deepcopy(tr0); x['id'] = uid(); mats.setdefault('transitions', []).append(x)
        prev['extra_material_refs'].append(x['id'])
        log.append(f'전환 {fmt(t_us)} {tr0["name"]}')

# 3) 효과음: "효과음" 소리 트랙
if FX.get('sfx'):
    ra = Project(FX.get('ref_audio', '틀')); rbi = ra.by_id()
    rtrack = next(t for t in ra.d['tracks'] if t['type'] == 'audio'); rseg = rtrack['segments'][0]
    rmat = rbi[rseg['material_id']][1]
    atrack = copy.deepcopy(rtrack); atrack.update(id=uid(), segments=[], name='효과음')
    total = d['duration']
    for e in FX['sfx']:
        dur = float(json.loads(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'json', e['file']],
                                              capture_output=True, text=True).stdout)['format']['duration'])
        t_us = max(0, round(e['t'] * US)); D = min(round(dur * US), total - t_us)
        if D < 0.1 * US: continue
        if DRY: log.append(f'효과음 {fmt(t_us)} {os.path.basename(e["file"])} {e.get("why", "")}'); continue
        m = copy.deepcopy(rmat); m.update(id=uid(), path=e['file'], name=nfc(os.path.basename(e['file'])), duration=round(dur * US), local_material_id=uid())
        mats['audios'].append(m)
        s = copy.deepcopy(rseg); s.update(id=uid(), material_id=m['id'], source_timerange={'start': 0, 'duration': D},
                                          target_timerange={'start': t_us, 'duration': D}, volume=e.get('vol', 0.35), speed=1.0)
        refs = []
        for r in rseg['extra_material_refs']:
            if r in rbi:
                k, x = rbi[r]; x = copy.deepcopy(x); x['id'] = uid(); mats.setdefault(k, []).append(x); refs.append(x['id'])
        s['extra_material_refs'] = refs
        atrack['segments'].append(s)
        log.append(f'효과음 {fmt(t_us)} {os.path.basename(e["file"])} {e.get("why", "")}')
    if not DRY and atrack['segments']:
        atrack['segments'].sort(key=lambda x: x['target_timerange']['start'])
        d['tracks'] = [t for t in d['tracks'] if not (t['type'] == 'audio' and t.get('name') == '효과음')] + [atrack]

print('\n'.join(log))
if DRY: sys.exit(0)
print('백업:', p.backup('연출전', os.getcwd()))
for i, t in enumerate(d['tracks']):
    for s in t['segments']: s['track_render_index'] = i
p.save()
print('완료:', NAME, '| 검증 오류:', validate(d) or '없음')
