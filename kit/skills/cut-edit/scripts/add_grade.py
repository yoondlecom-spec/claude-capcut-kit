#!/usr/bin/env python3
"""색보정: 사용자가 캡컷에서 직접 쓰는 방식(틀: 조정 트랙 밝기 + 필터 "크리스탈 클리어" 80%)을 그대로 빌려
촬영 구간에만 얹는다(챕터 영상·카드 같은 그래픽은 그대로).

- 밝기 값: 파일마다 평균 밝기(YAVG, 8장 표본)를 재서 기준값에 더한다. value = BASE + max(0, TARGET - YAVG) × K (최대 MAX)
  BASE·필터는 기준 프로젝트에 사용자가 넣은 값. 1103 원본 YAVG 104에 +0.07을 쓴 것이 출발점.
- 투사 화면·TV·모니터를 찍은 영상(화면이 이미 하얗게 날아감)은 밝기를 올리면 더 날아간다 → 출고결정.json에
  "밝기 보정 안 함": "이유"를 적고 이 스크립트를 건너뛴다(인물 구간만 캡컷 얼굴 보정). 2026-11-09 프로젝터 리뷰 사용자 수정.
- 이미 조정·필터 트랙이 있으면 지우고 다시 만든다(여러 번 돌려도 같다).
사용법: python -X utf8 add_grade.py <프로젝트> [--ref 틀] [--work <output 폴더>] [--base 0.07] [--dry-run]   (캡컷 종료 필요)
"""
import copy, json, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from capcut_lib import Project, require_closed, uid, validate, fmt

TARGET, K, MAX = 100, 0.005, 0.30
args = [a for i, a in enumerate(sys.argv[1:], 1) if not a.startswith('--') and sys.argv[i - 1] not in ('--ref', '--work', '--base')]
opt = {sys.argv[i]: sys.argv[i + 1] for i in range(1, len(sys.argv) - 1) if sys.argv[i] in ('--ref', '--work', '--base')}
NAME, REF = args[0], opt.get('--ref', os.environ.get('CUTEDIT_STYLE_REF', '틀'))
WORK = opt.get('--work', os.getcwd()); DRY = '--dry-run' in sys.argv


def yavg(path, cache={}):
    store = os.path.join(WORK, 'brightness.json')
    if not cache and os.path.exists(store): cache.update(json.load(open(store, encoding='utf-8')))
    if path in cache: return cache[path]
    d = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', path], capture_output=True, text=True).stdout)
    vals = []
    for i in range(1, 9):
        r = subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(d * i / 9), '-i', path, '-frames:v', '1', '-vf',
                            'scale=320:-1,signalstats,metadata=print:key=lavfi.signalstats.YAVG:file=-', '-f', 'null', '-'],
                           capture_output=True, text=True, encoding='utf-8', errors='replace')
        vals += [float(x.split('=')[1]) for x in r.stdout.split() if x.startswith('lavfi.signalstats.YAVG=')]
    cache[path] = round(sum(vals) / len(vals), 1) if vals else TARGET
    json.dump(cache, open(store, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return cache[path]


_df = os.path.join(WORK, '출고결정.json')  # 2026-11-09 프로젝터 리뷰: 화면(프로젝터·TV·모니터)이 주인공이고 이미 하얗게 날아간 영상은 밝기를 올리지 않는다
_nog = (json.load(open(_df, encoding='utf-8')).get(NAME, {}) if os.path.exists(_df) else {}).get('밝기 보정 안 함')
if _nog: sys.exit(f'밝기 보정 안 함(출고결정.json): {_nog} — 인물 구간은 캡컷 얼굴 보정을 권한다')
ref = Project(REF); rm = ref.mats
rid = {x['id']: (k, x) for k, v in rm.items() if isinstance(v, list) for x in v if isinstance(x, dict) and 'id' in x}
radj = next(t for t in ref.d['tracks'] if t['type'] == 'adjust')
# 필터 트랙: 윈도우 저장본은 type 'filter', 맥 캡컷이 다시 저장한 프로젝트는 필터 트랙도 type 'adjust'로 나온다(2026-11-14 확인) → 조정 트랙이 아닌 다른 쪽을 쓴다
rfil = next((t for t in ref.d['tracks'] if t['type'] == 'filter'), None)  # 없으면(2026-11 본편은 조정 트랙만 썼다) 필터는 넣지 않는다
aseg0, fseg0 = radj['segments'][0], (rfil['segments'][0] if rfil else None)
aref = {rid[r][1]['type'] if rid[r][0] == 'effects' else rid[r][0]: rid[r][1] for r in aseg0['extra_material_refs']}
base = aref['brightness']['value']
# 기준 프로젝트에 구간마다 값이 다르게 들어 있으면(파일 밝기에 맞춰 조정한 결과) 가장 많이 쓴 값을 기준값으로 한다(2026-11 본편: 0.07이 최빈, 첫 구간은 어두운 밤 장면의 0.183이었다)
from collections import Counter as _C
_vals = [round(rid[r][1]['value'], 3) for sg in radj['segments'] for r in sg['extra_material_refs'] if rid[r][0] == 'effects' and rid[r][1].get('type') == 'brightness']
if _vals: base = _C(_vals).most_common(1)[0][0]
if '--base' in opt: base = float(opt['--base'])  # 기준 프로젝트가 없는 컴퓨터(틀만 있음): 학습기록 5번 +0.07
fil = rid[fseg0['material_id']][1] if fseg0 else None
print(f'기준 {REF}: 밝기 {base:+.3f}, 필터 ' + (f'"{fil.get("name")}" {fil.get("value", 0):.2f}' if fil else '없음'))

if not DRY: require_closed()
p = Project(NAME); d, mats = p.d, p.mats; bi = p.by_id()
vtr = p.main_video()
ranges = []  # [시작, 끝, 밝기]
for s in sorted(vtr['segments'], key=lambda s: s['target_timerange']['start']):
    path = bi[s['material_id']][1]['path']
    if any(k in path.replace('\\', '/') for k in ('/remotion/', '/onlineMaterial/')): continue  # 그래픽(챕터 영상·채널 엔딩)은 보정하지 않는다
    v = round(min(MAX, base + max(0, TARGET - yavg(path)) * K), 3)
    a, b = s['target_timerange']['start'], s['target_timerange']['start'] + s['target_timerange']['duration']
    if ranges and ranges[-1][1] >= a - 1000 and ranges[-1][2] == v: ranges[-1][1] = b
    else: ranges.append([a, b, v])
from collections import Counter
print('구간', len(ranges), '| 밝기 값별 시간(초):', {k: round(sum(r[1] - r[0] for r in ranges if r[2] == k) / 1e6) for k in sorted({r[2] for r in ranges})})
if DRY: sys.exit(0)
print('백업:', p.backup('색보정전', WORK))
d['tracks'] = [t for t in d['tracks'] if t['type'] not in ('adjust', 'filter')]
atr = copy.deepcopy(radj); atr.update(id=uid(), segments=[]); ftr = None
if rfil: ftr = copy.deepcopy(rfil); ftr.update(id=uid(), segments=[])
for k in ('placeholders', 'effects', 'hsl'): mats.setdefault(k, [])
for n, (a, b, v) in enumerate(ranges, 1):
    ph = copy.deepcopy(rid[aseg0['material_id']][1]); ph.update(id=uid(), name=f'조정{n}'); mats['placeholders'].append(ph)
    refs = []
    for r in aseg0['extra_material_refs']:
        k, x = rid[r]; x = copy.deepcopy(x); x['id'] = uid()
        if x.get('type') == 'brightness': x['value'] = v
        mats[k].append(x); refs.append(x['id'])
    s = copy.deepcopy(aseg0); s.update(id=uid(), material_id=ph['id'], extra_material_refs=refs, target_timerange={'start': a, 'duration': b - a})
    atr['segments'].append(s)
    if ftr is not None:
        f = copy.deepcopy(fil); f['id'] = uid(); mats['effects'].append(f)
        s = copy.deepcopy(fseg0); s.update(id=uid(), material_id=f['id'], extra_material_refs=[], target_timerange={'start': a, 'duration': b - a})
        ftr['segments'].append(s)
i = d['tracks'].index(vtr) + 1
d['tracks'][i:i] = [atr] + ([ftr] if ftr is not None else [])  # 메인 영상 바로 위 → 그래픽 트랙(카드·표기)과 자막은 보정 영향을 받지 않는다
for n, t in enumerate(d['tracks']):
    for s in t['segments']: s['track_render_index'] = n
p.save()
print('완료:', NAME, f'조정 {len(atr["segments"])}·필터 {len(ftr["segments"]) if ftr is not None else 0}개 | 검증 오류:', validate(d) or '없음')
