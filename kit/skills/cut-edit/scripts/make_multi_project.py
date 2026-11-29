#!/usr/bin/env python3
"""촬영본 여러 개용 캡컷 프로젝트 생성: 편집 계획(클립 목록)대로 여러 파일의 구간을 메인 트랙에 이어 놓고 자막을 넣는다.

- 틀 프로젝트가 따로 없어도 된다. 기존 캡컷 프로젝트 하나(base_project)를 복사해 형식만 빌리고,
  영상 재료는 overlays.py처럼 기존 재료를 복제해 경로·길이·크기만 바꾼다(캡컷이 열 때 파일을 읽어 변환본을 만든다).
- 원본 촬영 파일을 그대로 쓴다. 회전·세로 영상은 캡컷이 파일 정보를 보고 맞춘다(화면 확인 필요).
- 자막은 편집본 타임라인 기준 SRT(subs)를 넣는다. 꾸밈은 넣지 않으므로(흰색 기본) 만든 뒤 vlog_polish.py로 자막 기본 꾸밈을 적용한다.
- 챕터 표시(time_marks)는 클립의 "chapter" 값이 바뀌는 지점에 넣는다.
설정(work_dir/edit_plan.json):
  {"base_project": "1103", "project_name": "여행브이로그_컷편집", "subs": "timeline.srt",
   "clips": [{"file": "/abs/a.mp4", "in": 0.3, "out": 5.0, "chapter": "여수 가는 길", "volume": 1.0, "rotation": 180}, ...]}
  rotation: 회전 정보가 잘못 기록된 파일(캡컷에서 뒤집혀 보임)을 바로잡을 때
사용법: python3 make_multi_project.py edit_plan.json [--dry-run]   (적용은 캡컷 종료 필요)
"""
import copy, json, os, shutil, subprocess, sys, time
sys.path.insert(0, os.path.dirname(__file__))
from capcut_lib import (DRAFTS, Project, clean_caches, read_srt, require_closed, set_text, uid, validate, fmt, nfc)

args = [a for a in sys.argv[1:] if not a.startswith('--')]
DRY = '--dry-run' in sys.argv
plan_p = os.path.abspath(args[0] if args else 'edit_plan.json')
plan = json.load(open(plan_p, encoding='utf-8'))
base = os.path.dirname(plan_p)
NAME = plan['project_name']
SRC, DST = os.path.join(DRAFTS, plan['base_project']), os.path.join(DRAFTS, NAME)

# 회전 점검 결과(rotation.json, rotation_check.py)를 반영: "fixed"로 판단한 원본은 회전 정보를 바로잡은 사본으로 바꾼다.
# rotation.json은 계획 파일 폴더부터 위로 올라가며 찾는다(보통 <영상 폴더>/output).
import unicodedata
_nk = lambda s: unicodedata.normalize('NFC', os.path.abspath(s).replace('\\', '/'))
_d, _rj = base, None
for _ in range(4):
    if os.path.exists(os.path.join(_d, 'rotation.json')): _rj = os.path.join(_d, 'rotation.json'); break
    _d = os.path.dirname(_d)
if _rj:
    _rot = {_nk(k): v for k, v in json.load(open(_rj, encoding='utf-8')).items() if not k.startswith('_')}
    _n = 0
    for c in plan['clips']:
        r = _rot.get(_nk(c['file']))
        if r and r.get('decision') == 'fixed' and r.get('use'):
            c['file'] = r['use']; _n += 1
        if r and r.get('decision') == 'fixed' and c.get('rotation'):  # 사본에 클립 회전까지 걸면 두 번 돌아 거꾸로 된다
            print('  회전 사본에 걸린 클립 회전 설정을 지움:', os.path.basename(c['file']), c.pop('rotation'))
    print(f'회전 점검 반영({_rj}): 사본으로 바꾼 클립 {_n}개')


def probe(path):
    j = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration:stream=codec_type,width,height',
                                   '-of', 'json', path], capture_output=True, text=True).stdout)
    v = next(s for s in j['streams'] if s['codec_type'] == 'video')
    return float(j['format']['duration']), v['width'], v['height'], any(s['codec_type'] == 'audio' for s in j['streams'])


# 클립 검사(파일 존재·구간 범위)
info, total, problems = {}, 0.0, []
for c in plan['clips']:
    f = c['file']
    if f not in info:
        if not os.path.exists(f):
            problems.append(f'파일 없음: {f}'); continue
        info[f] = probe(f)
    dur = info[f][0]
    c['in'] = max(0.0, c.get('in', 0.0)); c['out'] = min(dur, c.get('out', dur))
    if c['out'] - c['in'] < 0.2:
        problems.append(f"구간이 너무 짧음: {os.path.basename(f)} {c['in']}~{c['out']}")
    total += (c['out'] - c['in']) / c.get('speed', 1.0)
subs = read_srt(os.path.join(base, plan['subs'])) if plan.get('subs') else []
print(f"클립 {len(plan['clips'])}개(파일 {len(info)}개), 길이 {fmt(total * 1e6)}, 자막 {len(subs)}개")
if problems:
    sys.exit('\n'.join(problems))
if DRY:
    sys.exit(0)

require_closed()
if os.path.exists(DST):
    sys.exit(f'이미 있습니다: {DST} (다른 이름을 쓰거나 기존 폴더를 백업 폴더로 옮긴 뒤 실행)')
shutil.copytree(SRC, DST)
proj = json.load(open(os.path.join(DST, 'Timelines', 'project.json'), encoding='utf-8'))
old_tid = proj['main_timeline_id']
clean_caches(DST, old_tid)
tid, pid, did, now = uid(), uid(), uid(), int(time.time() * 1e6)
os.rename(os.path.join(DST, 'Timelines', old_tid), os.path.join(DST, 'Timelines', tid))
proj.update(id=pid, main_timeline_id=tid, create_time=now, update_time=now)
proj['timelines'][0].update(id=tid, create_time=now, update_time=now)
json.dump(proj, open(os.path.join(DST, 'Timelines', 'project.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
lay_p = os.path.join(DST, 'timeline_layout.json')
if os.path.exists(lay_p):
    lay = json.load(open(lay_p, encoding='utf-8')); lay['dockItems'][0]['timelineIds'] = [tid]
    json.dump(lay, open(lay_p, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))

p = Project(NAME)
d, mats = p.d, p.mats
bi = p.by_id()
vtrack = p.main_video(); ttrack = p.main_subs()
vseg0 = copy.deepcopy(next(s for s in vtrack['segments'] if s.get('speed', 1.0) == 1.0))
vmat0 = copy.deepcopy(bi[vseg0['material_id']][1])
tseg0 = copy.deepcopy(ttrack['segments'][0]); tmat0 = copy.deepcopy(bi[tseg0['material_id']][1])
# 틀의 트랙은 메인 영상·본 자막만 남기고 비운다(카드·챕터·음악 트랙 등은 이 영상과 무관)
d['tracks'] = [t for t in d['tracks'] if t is vtrack or t is ttrack]
vtrack['segments'], ttrack['segments'] = [], []
keep_refs = set(vseg0['extra_material_refs'] + tseg0['extra_material_refs'])
for k, v in mats.items():
    if isinstance(v, list) and k not in ('videos', 'texts'):
        mats[k] = [x for x in v if not isinstance(x, dict) or x.get('id') in keep_refs or 'id' not in x]
mats['videos'], mats['texts'] = [], []
for k in ('audios', 'transitions', 'stickers', 'effects', 'video_effects'):
    if isinstance(mats.get(k), list):
        mats[k] = []


def clone(seg0):
    out = []
    for r in seg0['extra_material_refs']:
        k, x = bi[r]
        if k == 'transitions':
            continue
        x = copy.deepcopy(x); x['id'] = uid()
        if k == 'material_animations':
            x['animations'] = []  # 틀 클립의 페이드 아웃 등을 복사하지 않는다(긴 클립 중간이 어두워졌다, 2026-11-06)
        mats.setdefault(k, []).append(x); out.append(x['id'])
    return out


pos, marks, last_ch = 0, [], None
for c in plan['clips']:
    f = c['file']; dur, w, h, has_a = info[f]; sp = c.get('speed', 1.0)
    m = copy.deepcopy(vmat0)
    m.update(id=uid(), path=f, material_name=nfc(os.path.basename(f)), duration=round(dur * 1e6), width=w, height=h,
             has_audio=has_a, type='video', local_material_id='', media_path='')
    m['crop'] = {'upper_left_x': 0.0, 'upper_left_y': 0.0, 'upper_right_x': 1.0, 'upper_right_y': 0.0,
                 'lower_left_x': 0.0, 'lower_left_y': 1.0, 'lower_right_x': 1.0, 'lower_right_y': 1.0}
    m['crop_ratio'] = 'free'; m['crop_scale'] = 1.0
    mats['videos'].append(m)
    src_us, sdur = round(c['in'] * 1e6), round((c['out'] - c['in']) * 1e6)
    tdur = round(sdur / sp)
    s = copy.deepcopy(vseg0)
    s.update(id=uid(), material_id=m['id'], source_timerange={'start': src_us, 'duration': sdur},
             target_timerange={'start': pos, 'duration': tdur}, speed=sp, volume=c.get('volume', 1.0), visible=True)
    s['clip'] = {'scale': {'x': 1.0, 'y': 1.0}, 'rotation': float(c.get('rotation', 0.0)), 'transform': {'x': 0.0, 'y': 0.0},
                 'flip': {'vertical': False, 'horizontal': False}, 'alpha': 1.0}
    s['extra_material_refs'] = clone(vseg0)
    for r in s['extra_material_refs']:  # 배속 재료도 같이
        k, x = p.by_id()[r]
        if k == 'speeds':
            x['speed'] = sp
    vtrack['segments'].append(s)
    ch = c.get('chapter')
    if ch and ch != last_ch:
        marks.append({'id': uid(), 'time_range': {'start': pos, 'duration': 0}, 'color': '#FFC400', 'title': ch}); last_ch = ch
    pos += tdur
total_us = pos

for a, b, text in subs:
    na, nb = round(a * 1e6), round(min(b * 1e6, total_us))
    if nb - na < 200000:
        continue
    m = copy.deepcopy(tmat0); m['id'] = uid(); set_text(m, text); mats['texts'].append(m)
    s = copy.deepcopy(tseg0)
    s.update(id=uid(), material_id=m['id'], target_timerange={'start': na, 'duration': nb - na})
    s['extra_material_refs'] = clone(tseg0)
    ttrack['segments'].append(s)
ss = sorted(ttrack['segments'], key=lambda s: s['target_timerange']['start'])
for x, y in zip(ss, ss[1:]):  # 겹치면 앞 자막을 줄인다
    xs, ys = x['target_timerange']['start'], y['target_timerange']['start']
    if xs + x['target_timerange']['duration'] > ys:
        x['target_timerange']['duration'] = max(100000, ys - xs)
ttrack['segments'] = ss

if marks:
    tm = mats.get('time_marks')
    if isinstance(tm, list) and tm:
        tm[0]['mark_items'] = marks
    else:
        mats['time_marks'] = [{'id': uid(), 'mark_items': marks}]
for i, t in enumerate(d['tracks']):
    for s in t['segments']:
        s['track_render_index'] = i
d['id'] = tid; d['duration'] = total_us
p.tid = tid; p.save()
meta_p = os.path.join(DST, 'draft_meta_info.json')
meta = json.load(open(meta_p, encoding='utf-8'))
meta.update(draft_fold_path=DST, draft_id=did, draft_name=NAME, tm_duration=total_us, tm_draft_create=now, tm_draft_modified=now)
# 미디어 패널 목록(type 0 = 가져온 영상): 틀의 항목 하나를 본떠 이번 파일들로 바꾼다
groups = meta.get('draft_materials') or []
g0 = next((g for g in groups if g.get('type') == 0 and g.get('value')), None)
if g0:
    item0 = g0['value'][0]; g0['value'] = []
    for f, (dur, w, h, _) in info.items():
        it = copy.deepcopy(item0)
        it.update(id=uid().lower(), file_Path=f, extra_info=nfc(os.path.basename(f)), duration=round(dur * 1e6), width=w, height=h,
                  metetype='video', create_time=int(time.time()), roughcut_time_range={'duration': round(dur * 1e6), 'start': 0})
        g0['value'].append(it)
json.dump(meta, open(meta_p, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
errs = validate(d)
print(f"완료: {DST}\n영상 조각 {len(vtrack['segments'])}개, 자막 {len(ttrack['segments'])}개, 챕터 표시 {len(marks)}개, 길이 {fmt(total_us)} | 검증 오류: {errs or '없음'}")
print('캡컷을 다시 열면 목록에 자동으로 나타납니다. 처음 열 때 4K 클립 변환으로 시간이 걸릴 수 있습니다.')
# 목록 표지: 틀 프로젝트 표지가 그대로 복사돼 모두 같아 보인다 → 영상 장면 + 제목으로 바꾼다(실패해도 프로젝트는 그대로)
try:
    subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'make_cover.py'), NAME,
                    *(['--title', plan['title']] if plan.get('title') else [])], check=True, timeout=300)
except Exception as e:
    print('표지 만들기 실패(프로젝트는 정상):', e, '→ make_cover.py로 따로 만든다')
