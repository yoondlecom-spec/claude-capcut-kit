#!/usr/bin/env python3
"""출고 검사 — 캡컷 프로젝트를 사용자에게 넘기기 전에 반드시 돌린다. 규칙을 기억에 맡기지 않고 결과물에서 기계적으로 확인한다.
불합격(FAIL)이 하나라도 있으면 종료 코드 1. 보고서에 이 표를 그대로 붙인다(통과 못 한 채 "완료"라고 하지 않는다).

검사 항목(각 항목은 references/의 규칙과 짝):
  1. 없는 파일            — 프로젝트가 가리키는 영상·소리 파일이 모두 있는가
  2. 자막 문장 경계       — 한 줄에 문장이 끝난 뒤 다음 문장 머리가 붙어 있지 않은가 / 줄이 이음말로 끝나지 않는가 (subtitle-rules 정리 1)
  3. 짧은 자막            — 0.8초 미만(경고)
  4. 자막 꾸밈            — check_flag 63, 크기 5, 위치 -0.80 (subtitle-rules 꾸밈). 세로(9:16) 캔버스는 크기 8 이상·위치 -0.60~0.30
  5. 회전                 — 회전 정보가 있는 촬영 파일마다 rotation.json에 판단이 있고, "fixed"면 사본을 쓰는가
  6. 밝기·색보정          — 평균 밝기(YAVG) 95 미만 파일 구간에 조정 트랙(밝기)이 덮여 있는가 (tool-map: 어두우면 보정)
  7. 협찬·제공 표기       — 광고/안내 표기 트랙이 있거나, 출고결정.json에 "표기 없음"과 이유가 있는가 (user-rules 15)
  8. 챕터                 — 챕터 표시가 있고 챕터 영상 수가 맞는가(경고)
  9-2. 이음새 자동 판정    — check_joins.py가 지운 말이 남았거나 앞뒤 말이 잘린 컷을 찾으면 불합격 (cut-judgement 5)
  14. 촬영본 사용·제외 표  — 촬영 폴더의 모든 파일이 쓰였거나 촬영본표.json에 제외 이유 + 장면 설명이 있는가 (cut-judgement 0)
  15. 나레이션·해설       — 나레이션 트랙·해설 자막이 있거나, 출고결정.json에 "나레이션 없음 이유"가 있는가 (vlog-multi 5)
  16. 그래픽 디자인        — 디자인.json(색·글꼴·움직임·위치·이유, 후보 2안 이상), 지난 영상과 같으면 이유 (remotion-design)
  18. 자막 숫자 표기      — "십이 볼트·엘이디" 같은 읽는 표기가 자막(본·해설)에 없는가
  19. 말 정정             — 정정.json의 틀린 말이 자막에 남지 않았는가
  20. 배속 대기 화면       — 3배속 이상·3초 이상 클립(경고)
  21. 훅 첫 화면·소리      — 0초 핵심 문구, 훅 안 2초 이상 무음(경고)
사용법: python -X utf8 release_check.py <프로젝트> [--work <output 폴더>]
"""
import json, os, subprocess, sys, unicodedata
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from capcut_lib import Project, fmt, clear_pending
from sub_segment import mid_sentence_breaks, SOFT_BEFORE, bare, spelled_numbers

args = [a for i, a in enumerate(sys.argv[1:], 1) if not a.startswith('--') and sys.argv[i - 1] != '--work']
NAME = args[0]
WORK = sys.argv[sys.argv.index('--work') + 1] if '--work' in sys.argv else os.getcwd()
nk = lambda s: unicodedata.normalize('NFC', s.replace('\\', '/'))
p = Project(NAME); d = p.d; bi = p.by_id()
rows = []
def row(name, ok, detail, level='FAIL'):
    rows.append((name, 'PASS' if ok else level, detail))

# 1. 없는 파일
paths = {nk(x['path']) for k in ('videos', 'audios') for x in p.mats.get(k, []) if x.get('path')}
missing = sorted(x for x in paths if not os.path.exists(x))
row('없는 파일', not missing, f'{len(missing)}개 ' + ', '.join(os.path.basename(m) for m in missing[:5]))

# 2·3. 자막
subs = sorted(p.main_subs()['segments'], key=lambda s: s['target_timerange']['start'])
txt = [(s['target_timerange']['start'], s['target_timerange']['duration'], p.text_of(s)) for s in subs]
mid = [(a, t) for a, _, t in txt if mid_sentence_breaks(t)]
tail = [(a, t) for a, _, t in txt if t.split() and bare(t.split()[-1]) in SOFT_BEFORE]
bad = mid + tail
row('자막 문장 경계', len(bad) <= 2, f'문장 중간에서 끝남 {len(mid)}줄, 이음말로 끝남 {len(tail)}줄' +
    (' — ' + ' / '.join(f'{fmt(a)} "{t}"' for a, t in bad[:4]) if bad else '') + (' (2줄 이하는 도치문 등 허용)' if 0 < len(bad) <= 2 else ''))
short = [(a, t) for a, du, t in txt if du < 800000]
row('짧은 자막(0.8초 미만)', len(short) <= max(10, len(txt) // 40), f'{len(short)}줄 / 전체 {len(txt)}줄', 'WARN')

# 4. 자막 꾸밈
tm = {m['id']: m for m in p.mats['texts']}
# 크기는 화면에 보이는 크기(글자 크기 × 클립 배율) — 윈도우 틀은 배율 0.33 + 크기 15 = 보이는 5 (2026-11-09 프로젝터 리뷰)
st = [(tm[s['material_id']].get('check_flag'), round(tm[s['material_id']].get('font_size', 0) * (((s.get('clip') or {}).get('scale') or {}).get('x') or 1.0)), round(s['clip']['transform']['y'], 2)) for s in subs]
_cv = d.get('canvas_config', {})
if _cv.get('height', 0) > _cv.get('width', 1):  # 세로 쇼츠(9:16): 큰 글씨, 아래 20%(플랫폼 버튼·설명 자리)를 피한 위치
    off = [x for x in st if not (x[0] == 63 and x[1] >= 8 and -0.6 <= x[2] <= 0.3)]
    row('자막 꾸밈(세로)', not off, f'세로 기준(상자 63·크기 8 이상·위치 -0.60~0.30)과 다른 줄 {len(off)}개' + (f' 예 {off[0]}' if off else ''))
else:
    # 훅 첫 10초의 큰 제목 문구(크기 5 초과)는 사용자 방식(2026-11-09 프로젝터 리뷰 "TV 사지말고 이거 사야 됩니다" 보이는 크기 13)이라 뺀다
    off = [x for x, s in zip(st, subs) if x != (63, 5, -0.8) and not (s['target_timerange']['start'] < 10e6 and x[1] > 5)]
    row('자막 꾸밈', not off, f'기준(상자 63·크기 5·위치 -0.80)과 다른 줄 {len(off)}개' + (f' 예 {off[0]}' if off else ''))

# 5. 회전
rotf = os.path.join(WORK, 'rotation.json')
rot = {nk(k): v for k, v in json.load(open(rotf, encoding='utf-8')).items() if not k.startswith('_')} if os.path.exists(rotf) else {}
uses = {nk(v['use']): k for k, v in rot.items() if v.get('decision') == 'fixed'}
vtr = p.main_video()
foot = [(s, nk(bi[s['material_id']][1]['path'])) for s in vtr['segments'] if not any(k in nk(bi[s['material_id']][1]['path']) for k in ('/remotion/', '/onlineMaterial/'))]  # 그래픽·채널 엔딩 제외
probs, n_rot = [], 0
for f in sorted({f for _, f in foot}):
    orig = uses.get(f, f)
    if not os.path.exists(orig): continue
    r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream_side_data=rotation', '-of', 'csv=p=0', orig],
                       capture_output=True, text=True).stdout.strip()
    ang = int(float(r.split(',')[0])) if r and r.split(',')[0].lstrip('-').replace('.', '').isdigit() else 0
    if ang == 0: continue
    n_rot += 1
    dec = rot.get(orig)
    if not dec or dec.get('decision') not in ('ok', 'fixed'): probs.append(f'{os.path.basename(orig)}({ang}°) 판단 없음(rotation_check.py scan)')
    elif dec.get('decision') == 'fixed' and f == orig: probs.append(f'{os.path.basename(orig)} 사본으로 안 바꿈')
_dbl = sorted({os.path.basename(f) for s, f in foot if f in uses and abs((s.get('clip') or {}).get('rotation', 0) or 0) > 1})
if _dbl: probs.append('회전 사본에 클립 회전까지 걸림(두 번 돌아 거꾸로): ' + ', '.join(_dbl))
row('회전', not probs, '; '.join(probs) or f'이 프로젝트에 쓴 파일 중 회전 정보 있는 {n_rot}개 모두 판단됨')

# 6. 밝기·색보정
bf = os.path.join(WORK, 'brightness.json')
br = {nk(k): v for k, v in json.load(open(bf, encoding='utf-8')).items()} if os.path.exists(bf) else {}
adj = [s for t in d['tracks'] if t['type'] == 'adjust' for s in t['segments']]
cov = lambda a, b: any(x['target_timerange']['start'] <= a + 1000 and b <= x['target_timerange']['start'] + x['target_timerange']['duration'] + 1000 for x in adj)
dark_unc, unmeasured = [], set()
for s, f in foot:
    y = br.get(uses.get(f, f), br.get(f))
    if y is None: unmeasured.add(os.path.basename(f)); continue
    a = s['target_timerange']['start']; b = a + s['target_timerange']['duration']
    if y < 95 and not cov(a, b): dark_unc.append(f'{fmt(a)} {os.path.basename(f)}(밝기 {y:.0f})')
# 출고결정.json "밝기 보정 안 함"(2026-11-09 프로젝터 리뷰: 투사 화면이 이미 하얗게 날아간 영상이라 사용자가 밝기 층을 전부 지우고 인물만 얼굴 보정)
_df6 = os.path.join(WORK, '출고결정.json')
_nog = (json.load(open(_df6, encoding='utf-8')).get(NAME, {}) if os.path.exists(_df6) else {}).get('밝기 보정 안 함')
if _nog: dark_unc, unmeasured = [], set()
row('밝기·색보정', not dark_unc and not unmeasured, f'보정 안 함: {_nog}' if _nog else (
    (f'측정 안 한 파일 {len(unmeasured)}개(add_grade.py가 잰다) ' if unmeasured else '') +
    (f'어두운데 보정 없는 구간 {len(dark_unc)}개 ' + ', '.join(dark_unc[:3]) if dark_unc else f'조정 구간 {len(adj)}개')))

# 7. 협찬·제공 표기
names = [t.get('name', '') for t in d['tracks']]
has_tag = any(k in n for n in names for k in ('광고', '안내', '협찬', '출처'))
dec = {}
df = os.path.join(WORK, '출고결정.json')
if os.path.exists(df): dec = json.load(open(df, encoding='utf-8')).get(NAME, {})
row('협찬·제공 표기', has_tag or bool(dec.get('표기 없음 이유')), '표기 트랙 있음' if has_tag else (f'표기 없음: {dec.get("표기 없음 이유")}' if dec.get('표기 없음 이유') else '표기 트랙도, 출고결정.json의 "표기 없음 이유"도 없음'))

# 8. 챕터
marks = d['materials'].get('time_marks', [{}])
nm = len(marks[0].get('mark_items', [])) if marks else 0
nch = sum(1 for s in vtr['segments'] if '/remotion/chapters/' in nk(bi[s['material_id']][1]['path']))
import glob as _g
_rendered = 0
for _pf in _g.glob(os.path.join(WORK, '**', '*edit_plan.json'), recursive=True):  # 이 프로젝트의 챕터 영상을 만들어 놓았는데 안 넣었으면 불합격
    if json.load(open(_pf, encoding='utf-8')).get('project_name') == NAME:
        _cj = os.path.join(os.path.dirname(_pf), 'chapters.json')
        if os.path.exists(_cj): _rendered = sum(1 for c in json.load(open(_cj, encoding='utf-8')) if os.path.exists(c.get('mp4', '')))
row('챕터', nch >= _rendered and (nm == 0 or nch >= nm - 1), f'표시 {nm}개, 챕터 영상 {nch}개' + (f' (만들어 둔 챕터 영상 {_rendered}개)' if _rendered else ''),
    'FAIL' if nch < _rendered else 'WARN')

# 9. 세세한 컷(user-rules 13): 말막힘·반복·추임새 컷을 단어 단위로 했는가 + 잘라낸 뒤 확인(cut-judgement 5)
import glob
plans = [f for f in glob.glob(os.path.join(WORK, '**', '*edit_plan.json'), recursive=True)
         if json.load(open(f, encoding='utf-8')).get('project_name') == NAME]
logs = [os.path.join(os.path.dirname(f), '컷기록.md') for f in plans if os.path.exists(os.path.join(os.path.dirname(f), '컷기록.md'))]
n_dis = 0
for lg in logs:
    for l in open(lg, encoding='utf-8'):
        c = l.split('|')
        if len(c) > 4 and c[3].strip() and c[3].strip() not in ('종류', '긴 쉼', '---') and not c[3].strip().startswith('포기'): n_dis += 1
cfgp = os.path.join(WORK, 'cutedit.json')
cc = len(json.load(open(cfgp, encoding='utf-8')).get('content_cuts', [])) if os.path.exists(cfgp) else 0
_nocut = dec.get('세세한 컷 없음 이유', '')  # 원래 말을 쓰지 않는 영상(나레이션으로 바꾼 쇼츠 등)만. 원래 말 조각을 어떻게 확인했는지 적는다
row('세세한 컷(말막힘·반복·추임새)', n_dis > 0 or cc > 0 or bool(_nocut),
    f'단어 단위 컷 {n_dis}곳(컷기록.md)' if n_dis else (f'내용 컷 {cc}곳(cutedit.json)' if cc else
    (f'해당 없음: {_nocut}' if _nocut else '컷 기록이 없음 — 쉼만 자르고 넘기지 않는다(fine_cut 또는 content_cuts)')))
# 9-1. 말 없는 장면 화면 확인(2026-11-06): 1초 이상 쉼을 소리만 보고 줄이지 않았는가(먹기·마시기·반응 장면 보호)
_ps = []
for f in plans:
    _pj = os.path.join(os.path.dirname(f), '긴쉼.json')
    if os.path.exists(_pj): _ps += json.load(open(_pj, encoding='utf-8'))
_nu = sum(p.get('status') == '미확인' for p in _ps)
_nk = sum(p.get('status') == 'keep' for p in _ps)
if _ps or n_dis:
    row('말 없는 장면 화면 확인', bool(_ps) and _nu == 0,
        f'1초 이상 쉼 {len(_ps)}곳 중 화면 보고 남김 {_nk}곳' if _ps and not _nu else
        (f'화면 미확인 {_nu}곳 — beta/visual_scan.py {NAME}로 보고 판정' if _ps else '긴쉼.json 없음(화면 확인 전 엔진) — make_fine 다시 + visual_scan.py'))
joins = [os.path.join(os.path.dirname(f), '이음새_확인.md') for f in plans if os.path.exists(os.path.join(os.path.dirname(f), '이음새_확인.md'))]
# 9-2. 잘못된 컷 자동 판정(2026-11-07 영천: 단어 시각이 어긋나 "그·자·이제"는 남고 "끝장입니다"가 잘림) — check_joins.py의 이음새_판정.json
_jf = [x for x in glob.glob(os.path.join(WORK, '**', '이음새_판정.json'), recursive=True) if NAME in x.replace('\\', '/')] + \
      [os.path.join(os.path.dirname(f), '이음새_판정.json') for f in plans if os.path.exists(os.path.join(os.path.dirname(f), '이음새_판정.json'))]
_jr = json.load(open(max(_jf, key=os.path.getmtime), encoding='utf-8')) if _jf else None
_n_disfl = n_dis - sum(1 for lg in logs for l in open(lg, encoding='utf-8') if any(k in l for k in ('되살림', '쉼 아님', '화면 보고', '깜빡임')))
if _jr is None:
    row('잘라낸 뒤 확인(이음새 자동 판정)', _n_disfl <= 0, 'check_joins.py를 돌리지 않음(말막힘 컷이 있으면 필수)' if _n_disfl > 0 else '말막힘 컷 없음')
else:
    _bad = [r for r in _jr if r.get('verdict') != 'ok']
    row('잘라낸 뒤 확인(이음새 자동 판정)', not _bad, f'컷 {len(_jr)}곳 중 잘못된 컷 {len(_bad)}곳' +
        (' — ' + ' / '.join(f"{r['file'][-6:]} {r['t']} {r['verdict']}({r['detail'].strip()})" for r in _bad[:3]) + ' → 되살리거나 정밀 정렬 뒤 다시' if _bad else ''))
    if _jf and os.path.getmtime(max(_jf, key=os.path.getmtime)) < max((os.path.getmtime(lg) for lg in logs), default=0):
        row('이음새 판정이 최신인가', False, '컷기록.md가 이음새 판정보다 나중에 바뀜 — check_joins.py 다시', 'FAIL')

# 10. 클립 위치가 편집 계획과 같은가(자막은 계획 기준이라 어긋나면 자막·영상이 안 맞는다).
#     캡컷이 파일을 못 찾은 채 열렸다가 다시 연결하면 일부 클립의 원본 시작이 0으로 바뀐 적이 있다(2026-11-06 쉽겟).
_bad = []
for _pf in plans:
    _cl = json.load(open(_pf, encoding='utf-8'))['clips']
    from capcut_lib import plan_expect
    for _s in sorted(vtr['segments'], key=lambda s: s['target_timerange']['start']):
        _c, _exp = plan_expect(_cl, _s['target_timerange']['start'])  # 조각의 편집 시각으로 계획 클립을 찾는다(줌으로 잘라도 맞음)
        if _c is None: continue  # 계획 밖(사용자가 붙인 엔딩 등)
        if abs(_s['source_timerange']['start'] / 1e6 - _exp) > 0.1:
            _bad.append(f"{fmt(_s['target_timerange']['start'])}(원본 {_s['source_timerange']['start'] / 1e6:.2f}초, 계획 {_exp:.2f}초)")
row('클립 위치 = 편집 계획', not _bad, f'다른 조각 {len(_bad)}개 ' + ', '.join(_bad[:4]) + (' → restore_sources.py' if _bad else '') if _bad or plans else '계획 파일 없음(확인 못 함)',
    'FAIL' if _bad else 'WARN')

# 11. 영상 클립의 인·아웃 애니메이션(페이드 아웃 등) — 틀 클립에서 복사돼 긴 클립 중간이 어두워진 적이 있다(2026-11-06)
_ma = {x['id']: x for x in d['materials'].get('material_animations', [])}
_an = [f"{fmt(s['target_timerange']['start'] + a.get('start', 0))} {a.get('name')}" for t in d['tracks'] if t['type'] == 'video' for s in t['segments']
       for r in s['extra_material_refs'] if r in _ma for a in _ma[r].get('animations', []) if a.get('start', 0) < s['target_timerange']['duration']]
row('영상 애니메이션(페이드 등)', not _an, f'{len(_an)}개 ' + ', '.join(_an[:4]) + (' → clear_anims.py' if _an else ''))

# 13. 색보정 트랙 위치·중복: 조정·필터는 메인 영상 바로 위(그래픽·자막 아래), 같은 구간에 두 번 걸리면 밝기가 겹친다
_tr = d['tracks']; _vi = _tr.index(vtr)
_gi = [i for i, t in enumerate(_tr) if t['type'] in ('adjust', 'filter')]
_above = [i for i in _gi if any(j < i and (_tr[j]['type'] == 'text' or (_tr[j]['type'] == 'video' and _tr[j] is not vtr)) for j in range(_vi + 1, len(_tr)))]
_ov = 0
_adj = [t for t in _tr if t['type'] == 'adjust']
for _x in range(len(_adj)):
    for _y in range(_x + 1, len(_adj)):
        for s1 in _adj[_x]['segments']:
            for s2 in _adj[_y]['segments']:
                a1, b1 = s1['target_timerange']['start'], s1['target_timerange']['start'] + s1['target_timerange']['duration']
                a2, b2 = s2['target_timerange']['start'], s2['target_timerange']['start'] + s2['target_timerange']['duration']
                _ov += max(0, min(b1, b2) - max(a1, a2))
_gp = []
if _above: _gp.append('색보정 트랙이 그래픽·자막 위에 있음(그것들까지 밝아짐)')
if _ov > 0.5e6: _gp.append(f'조정 트랙이 {_ov / 1e6:.1f}초 동안 두 번 겹쳐 걸림')
row('색보정 트랙 위치·중복', not _gp, '; '.join(_gp) or f'조정·필터 {len(_gi)}트랙, 메인 영상 바로 위')

# 12. 연출 기법 사용(user-rules 21) — 컷·자막만 하고 넘기지 않게 쓴 기법을 센다(경고)
_fx = {}
_vs0 = vtr['segments']
_fx['전환'] = sum(1 for s in _vs0 for r in s['extra_material_refs'] if r in bi and bi[r][0] == 'transitions')
_fx['줌·위치'] = sum(1 for s in _vs0 if abs(((s.get('clip') or {}).get('scale') or {}).get('x', 1) - 1) > 0.01)
_fx['배속'] = sum(1 for s in _vs0 if abs(s.get('speed', 1) - 1) > 0.01)
_fx['키프레임'] = sum(1 for t in d['tracks'] for s in t['segments'] if s.get('common_keyframes'))
_fx['효과음·BGM'] = sum(len(t['segments']) for t in d['tracks'] if t['type'] == 'audio')
_fx['그래픽 겹치기'] = sum(len(t['segments']) for t in d['tracks'] if t['type'] == 'video' and t is not vtr)
_kinds = sum(1 for v in _fx.values() if v)
row('연출 기법', _kinds >= 3, ', '.join(f'{k} {v}' for k, v in _fx.items()) + f' → {_kinds}종류' + ('' if _kinds >= 3 else ' (컷·자막 외 연출이 거의 없음 — capcut-fx.md)'), 'WARN')

# 14·15·16 공통: 영상마다 남기는 결정 파일({프로젝트 이름: {...}} 형식)
def _per_project(fname):
    fp = os.path.join(WORK, fname)
    return json.load(open(fp, encoding='utf-8')).get(NAME, {}) if os.path.exists(fp) else None

# 14. 촬영본 사용·제외 표(2026-11-07 사용자 지적: "촬영본을 마음대로 생략") — 촬영 폴더의 모든 파일이
#     프로젝트에 쓰였거나, 촬영본표.json에 제외 이유 + 화면을 보고 적은 장면 설명이 있어야 한다.
_MEDIA = ('.mp4', '.mov', '.jpg', '.jpeg', '.png', '.heic')
_srcdirs = {os.path.dirname(uses.get(f, f)) for _, f in foot}
_srcdirs = {x for x in _srcdirs if x and '/output' not in x and '회전보정' not in x}
_all = sorted({nk(os.path.join(dd, fn)) for dd in _srcdirs if os.path.isdir(dd) for fn in os.listdir(dd)
               if fn.lower().endswith(_MEDIA) and not fn.startswith('._')})
_usedstems = {os.path.splitext(os.path.basename(uses.get(f, f)))[0] for _, f in foot} | \
             {os.path.splitext(os.path.basename(x))[0] for x in paths}
_tab = _per_project('촬영본표.json')
_noreason, _noscene = [], []
for f in _all:
    stem = os.path.splitext(os.path.basename(f))[0]
    if any(stem in u for u in _usedstems): continue
    e = (_tab or {}).get(os.path.basename(f)) or (_tab or {}).get(stem)
    if not e or not str(e.get('이유', '')).strip(): _noreason.append(os.path.basename(f))
    elif not str(e.get('장면', '')).strip(): _noscene.append(os.path.basename(f))
_nused = sum(1 for f in _all if any(os.path.splitext(os.path.basename(f))[0] in u for u in _usedstems))
row('촬영본 사용·제외 표', _tab is not None and not _noreason and not _noscene,
    ('촬영본표.json에 이 프로젝트 항목 없음 — ' if _tab is None else '') +
    f'촬영 파일 {len(_all)}개 중 사용 {_nused}개' +
    (f', 이유 없이 빠진 파일 {len(_noreason)}개 ' + ', '.join(_noreason[:5]) if _noreason else '') +
    (f', 제외했는데 화면 확인(장면 설명) 없음 {len(_noscene)}개 ' + ', '.join(_noscene[:3]) if _noscene else ''))

# 15. 나레이션·해설(2026-11-07 사용자 지적: "나레이션을 안 만든다") — 말 없는 구간에 나레이션 트랙이나 해설 자막이
#     있어야 한다. 없으면 출고결정.json에 "나레이션 없음 이유"(사용자가 원치 않음 등)를 적는다. 비용은 묻되 대본은 내가 쓴다.
_nar = sum(len(t['segments']) for t in d['tracks'] if t['type'] == 'audio' and '나레이션' in t.get('name', ''))
_hae = sum(len(t['segments']) for t in d['tracks'] if t['type'] == 'text' and '해설' in t.get('name', ''))
_scr = [x for x in glob.glob(os.path.join(WORK, '**', '나레이션대본*'), recursive=True)]
row('나레이션·해설', bool(_nar or _hae or dec.get('나레이션 없음 이유')),
    f'나레이션 {_nar}개, 해설 자막 {_hae}줄' + (f', 대본 {len(_scr)}개' if _scr else '') if (_nar or _hae) else
    (f'없음: {dec.get("나레이션 없음 이유")}' if dec.get('나레이션 없음 이유') else
     '나레이션·해설 트랙도, 출고결정.json의 "나레이션 없음 이유"도 없음 — 말 없는 구간 대본을 써서 넣는다(vlog-multi 5절)'))

# 16. 그래픽 디자인(2026-11-07 사용자 지적: "카드가 매번 같고 단조롭다") — 영상마다 디자인을 새로 정하고 후보를 2안 이상 보여야 하며,
#     지난 영상과 같은 디자인이면 이유가 있어야 한다. 한 영상 안에서도 그래픽 종류가 하나뿐이면 경고.
_gfx = [nk(bi[s['material_id']][1]['path']) for t in d['tracks'] if t['type'] == 'video' for s in t['segments']
        if s['material_id'] in bi and '/remotion/' in nk(bi[s['material_id']][1].get('path', ''))]
_des = _per_project('디자인.json')
_KEYS = ('색', '글꼴', '움직임', '위치')
_sig = lambda x: tuple(json.dumps(x.get(k), ensure_ascii=False, sort_keys=True) for k in _KEYS)
_prev = []
for _pp in sorted(glob.glob(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'profiles', '*.json')), key=os.path.getmtime):
    _pj = json.load(open(_pp, encoding='utf-8')); _dz = _pj.get('design')
    if _dz and _pj.get('name') != NAME:  # 이 영상 자체의 프로필(compare_edit로 저장)은 "지난 영상"이 아니다
        _prev.append((os.path.basename(_pp), _dz))
if not _gfx and not _des:
    row('그래픽 디자인', bool(dec.get('그래픽 없음 이유')),
        f'그래픽 없음: {dec.get("그래픽 없음 이유")}' if dec.get('그래픽 없음 이유') else '그래픽도, 출고결정.json의 "그래픽 없음 이유"도 없음 — remotion-design.md')
else:
    _gp2 = []
    if not _des: _gp2.append('디자인.json에 이 프로젝트 항목 없음(색·글꼴·움직임·위치·이유)')
    else:
        _miss = [k for k in _KEYS + ('이유',) if not _des.get(k)]
        if _miss: _gp2.append('디자인.json 빈 칸: ' + ', '.join(_miss))
        _cand = [c for c in _des.get('후보', []) if os.path.exists(c)]
        if len(_cand) < 2: _gp2.append(f'후보 정지 화면 {len(_cand)}개(2안 이상 만들어 비교)')
        _same = [n for n, z in _prev if _sig(z) == _sig(_des)]
        if _same and not _des.get('같은 디자인 이유'): _gp2.append('지난 영상과 같은 디자인: ' + ', '.join(_same) + ' ("같은 디자인 이유" 없음)')
    row('그래픽 디자인', not _gp2, '; '.join(_gp2) or f"스타일 '{_des.get('스타일', '')}', 후보 {len(_des.get('후보', []))}안, 그래픽 {len(_gfx)}개")
    _kinds_g = {os.path.splitext(os.path.basename(x))[0].split('_')[0].rstrip('0123456789') for x in _gfx}
    if len(_gfx) >= 3:
        row('그래픽 종류', len(_kinds_g) >= 2, f'{len(_gfx)}개, {len(_kinds_g)}종류: ' + ', '.join(sorted(_kinds_g))[:120], 'WARN')

# 17. 구성·인트로 훅(2026-11-07 사용자 지적: "시간 순 배열은 판단한 거냐, 그냥 한 거냐 / 인트로 훅이 없다 / 유튜브 영상이라는 개념이 없냐")
#     편집 = 촬영 소스로 가장 좋은 이야기를 만드는 것. 구성.json에 순서를 왜 그렇게 했는지와 훅(첫 장면)을 적고,
#     계획에서 hook:true 클립이 영상 맨 앞(0초)에 있고, 본문의 뒤쪽(또는 다른 파일)에서 끌어온 미리보기인지 확인한다.
_st = _per_project('구성.json')
_sp = []
if _st is None: _sp.append('구성.json에 이 프로젝트 항목 없음(훅·순서 이유) — cut-judgement.md 1절')
else:
    if not str(_st.get('순서 이유', '')).strip(): _sp.append('"순서 이유" 없음(시간순이면 왜 시간순이 최선인지)')
    if not _st.get('훅') and not str(_st.get('훅 없음 이유', '')).strip(): _sp.append('"훅"도 "훅 없음 이유"도 없음')
_hk = []
for _pf in plans:
    _cl = json.load(open(_pf, encoding='utf-8'))['clips']
    _t = 0.0
    for _i, _c in enumerate(_cl):
        _d = (_c['out'] - _c['in']) / (_c.get('speed') or 1)
        if _c.get('hook'): _hk.append((_t, _d, _c, _cl))
        _t += _d
if _st and _st.get('훅'):
    if not _hk: _sp.append('구성.json에 훅이 있는데 계획에 hook:true 클립이 없음')
    else:
        if _hk[0][0] > 0.05: _sp.append(f'훅이 영상 맨 앞이 아님({_hk[0][0]:.1f}초부터)')
        _hl = sum(x[1] for x in _hk)
        if _hl > 60: _sp.append(f'훅이 너무 김({_hl:.0f}초, 60초 이하)')
        _cl = _hk[0][3]
        _body = [c for c in _cl if not c.get('hook') and not c.get('graphic')]
        _src = [x[2] for x in _hk if not x[2].get('graphic')]
        _preview = any(not _body or h['file'] != _body[0]['file'] or h['in'] > _body[0]['in'] + 5 for h in _src)
        if not _preview: _sp.append('훅이 본문 첫 장면을 그대로 이어 쓴 것(미리보기가 아님)')
row('구성·인트로 훅', not _sp, '; '.join(_sp) or
    (f"훅 {sum(x[1] for x in _hk):.0f}초({len(_hk)}조각) · 순서: {str(_st.get('순서 이유'))[:60]}" if _hk else f"훅 없음: {_st.get('훅 없음 이유')}"))


# 18~21: 2026-11-09 프로젝터 리뷰 — 사용자가 고친 최종본에서 배운 것(compare_edit). 사용자 확인: "맞아, 반영해"
_alls = [(s['target_timerange']['start'], p.text_of(s), t.get('name', '')) for t in d['tracks'] if t['type'] == 'text' for s in t['segments']]
# 18. 자막 숫자 표기 — 음성 대본의 읽는 표기("십이 볼트", "엘이디")를 자막에 넣지 않는다. 자막은 12V·LED, 대본만 읽는 표기.
_sp18 = [(a, x) for a, t, _ in _alls for x in spelled_numbers(t)]
row('자막 숫자 표기', not _sp18, f'읽는 표기 {len(_sp18)}곳' + (' — ' + ', '.join(f'{fmt(a)} "{x}"' for a, x in _sp18[:5]) +
    ' (자막은 숫자·영문으로. 나레이션 대본의 "sub"에 자막 표기를 따로 적는다)' if _sp18 else ''))
# 19. 말 정정 — 잘못 말한 수치(정정.json {프로젝트: [{"말": "300만 원대", "바른 값": "289만 원대"}]})가 자막에 그대로 남지 않았는가.
#     그래픽만 고치고 자막은 "300만 원대"로 둬서 사용자가 고쳤다. 그래픽은 그 말 바로 옆에 둔다.
_fx19 = _per_project('정정.json') or []
_nw = lambda t: ''.join(t.split())
_left19 = [(a, c['말'], c.get('바른 값', '')) for c in _fx19 for a, t, _ in _alls if _nw(c['말']) in _nw(t)]
row('말 정정', not _left19, (f'정정 {len(_fx19)}건 중 자막에 틀린 말이 남은 곳 {len(_left19)} — ' +
    ', '.join(f'{fmt(a)} "{w}"→"{r}"' for a, w, r in _left19[:4])) if _left19 else
    (f'정정 {len(_fx19)}건 모두 자막 반영' if _fx19 else '정정.json 없음(틀리게 말한 수치가 없을 때만)'), 'FAIL' if _fx19 else 'WARN')
# 20. 배속 대기 화면 — 검색·로딩·기다리는 화면을 배속으로 남기지 않는다(사용자가 6배속 43초를 통째로 지움). 같은 시연 반복도 하나만.
_w20 = [s for s in vtr['segments'] if s.get('speed', 1) >= 3 and s['target_timerange']['duration'] >= 3e6]
row('배속 대기 화면', not _w20, f'{len(_w20)}곳 ' + ', '.join(f"{fmt(s['target_timerange']['start'])}({s['speed']:.0f}배속)" for s in _w20[:4]) +
    ' — 기다리는 화면이면 지운다. 정보가 있는 타임랩스면 그대로' if _w20 else '없음', 'WARN')
# 21. 훅 첫 화면 — 0초에 핵심 문구 자막이 있고(사용자가 "TV 사지말고 이거 사야 됩니다"를 넣음), 훅 안에 소리가 비는 곳이 없는가(제목 화면에 음악을 깖)
_hk_end = max([x[0] + x[1] for x in _hk], default=0) * 1e6 if '_hk' in dir() else 0
_p21 = []
if _hk_end:
    _first = min((a for a, t, n in _alls if '해설' not in n), default=1e12)
    if _first > 0.5e6: _p21.append(f'첫 자막이 {_first / 1e6:.1f}초에 나옴(0초에 핵심 문구)')
    _snd = [(s['target_timerange']['start'], s['target_timerange']['start'] + s['target_timerange']['duration']) for s in vtr['segments'] if s.get('volume', 1) > 0.05] +            [(s['target_timerange']['start'], s['target_timerange']['start'] + s['target_timerange']['duration']) for t in d['tracks'] if t['type'] == 'audio' for s in t['segments']]
    _t = 0
    while _t < _hk_end:
        if not any(a <= _t < b for a, b in _snd):
            _e = min([a for a, b in _snd if a > _t] + [_hk_end])
            if _e - _t >= 2e6: _p21.append(f'{fmt(_t)}부터 {(_e - _t) / 1e6:.1f}초 소리 없음(음악·효과음)')
            _t = _e
        else: _t = max(b for a, b in _snd if a <= _t < b)
row('훅 첫 화면·소리', not _p21, '; '.join(_p21) or ('0초 문구·소리 있음' if _hk_end else '훅 없음'), 'WARN')

fail = [r for r in rows if r[1] == 'FAIL']
out = [f'# 출고 검사 — {NAME}', '', f'결과: **{"불합격" if fail else "합격"}** (FAIL {len(fail)}, WARN {sum(1 for r in rows if r[1] == "WARN")})', '',
       '| 항목 | 결과 | 내용 |', '|---|---|---|'] + [f'| {a} | {b} | {c} |' for a, b, c in rows]
open(os.path.join(WORK, f'출고검사_{NAME}.md'), 'w', encoding='utf-8').write('\n'.join(out) + '\n')
print('\n'.join(out))
if not fail: clear_pending(NAME)  # 합격하면 Stop 훅(hook_release_gate.py)의 대기 목록에서 내린다
sys.exit(1 if fail else 0)
