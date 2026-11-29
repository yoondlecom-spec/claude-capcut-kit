#!/usr/bin/env python3
"""3단계 캡컷 프로젝트 생성: 틀 프로젝트를 복사해 남길 구간대로 영상 조각을 놓고 교정 자막을 넣는다.

- 틀(template_project): 사용자가 캡컷에서 원본 영상을 올리고 자동 자막을 뽑은 프로젝트.
  그 안의 영상 재료·글자 스타일·단어별 시각 기록(extra_info)을 그대로 이어받는다.
- 영상은 반드시 원본 촬영 파일을 쓴다(캡컷 720p 변환본이 이미 있어 바로 재생됨). 새로 인코딩한 파일을 쓰면
  캡컷이 변환을 다시 시작해 미리보기가 멈출 수 있다.
- 이 스크립트는 자막 문구·시점만 넣는다(글자는 흰색 기본값). 만든 뒤 자막 기본 꾸밈(references/subtitle-rules.md 확정값,
  vlog_polish.py의 vlog_sub)을 꼭 적용한다. 세부 꾸밈만 사용자가 캡컷에서 정한다.
- 캡컷은 실행될 때 저장 폴더의 새 프로젝트를 스스로 목록에 올리므로 목록 파일(root_meta_info.json)은 건드리지 않는다.
설정: template_project, project_name, srt_corrected(MP3 타임라인, 교정 끝난 자막), offset
사용법: python3 make_project.py [cutedit.json]   (캡컷 종료 필요)
"""
import copy, json, os, shutil, sys, time
sys.path.insert(0, os.path.dirname(__file__))
from capcut_lib import (DRAFTS, Project, clean_caches, load_config, read_srt, require_closed, save_state, set_text, uid, validate, fmt)

cfg = load_config(sys.argv[1] if len(sys.argv) > 1 else None)
require_closed()
SRC, NAME = os.path.join(DRAFTS, cfg['template_project']), cfg['project_name']
DST = os.path.join(DRAFTS, NAME)
if os.path.exists(DST):
    sys.exit(f'이미 있습니다: {DST} (다른 이름을 쓰거나 기존 폴더를 백업 폴더로 옮긴 뒤 실행)')
_t = Project(cfg['template_project'])  # 복사하기 전에 틀을 확인(형식·버전, 영상·자막). 중간에 실패하면 반쯤 만든 프로젝트가 남는다
if not (_t.main_video() and _t.main_video()['segments'] and _t.track('text') and _t.track('text')['segments']):
    sys.exit(f"틀 프로젝트({cfg['template_project']})에 원본 영상과 캡컷 자동 자막이 있어야 합니다.")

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
vtrack = p.main_video(); ttrack = p.track('text')
vseg0, tseg0 = copy.deepcopy(vtrack['segments'][0]), copy.deepcopy(ttrack['segments'][0])
# 틀의 자동 자막 단어별 시각은 틀 타임라인 기준 → 원본 시각으로 바꾸려면 틀 영상의 시작점이 필요
save_state(cfg, asr_offset=round(vseg0['source_timerange']['start'] / 1e6 - vseg0['target_timerange']['start'] / 1e6, 6))  # cutedit.json은 건드리지 않는다
tmat0 = copy.deepcopy(bi[tseg0['material_id']][1])
for r in vseg0['extra_material_refs'] + tseg0['extra_material_refs'] + [tseg0['material_id']]:  # 틀 조각 재료는 새로 만든다
    k, x = bi[r]; mats[k] = [y for y in mats[k] if y['id'] != x['id']]
mats['texts'] = []
for v in mats['videos']:
    v['path'] = cfg['video']; v['material_name'] = os.path.basename(cfg['video'])

keep = json.load(open(os.path.join(cfg['work_dir'], 'keep_segments.json')))
vsegs, pos = [], 0
for a, b in keep:
    s = copy.deepcopy(vseg0); start, dur = round(a * 1e6), round((b - a) * 1e6)
    s.update(id=uid(), source_timerange={'start': start, 'duration': dur}, target_timerange={'start': pos, 'duration': dur})
    refs = []
    for r in vseg0['extra_material_refs']:
        k, x = bi[r]; x = copy.deepcopy(x); x['id'] = uid(); mats[k].append(x); refs.append(x['id'])
    s['extra_material_refs'] = refs
    vsegs.append(s); pos += dur
vtrack['segments'] = vsegs
total = pos


def to_new(mp3):
    v, acc = mp3 + cfg['offset'], 0.0
    for a, b in keep:
        if v < a:
            return None
        if v <= b:
            return acc + v - a
        acc += b - a


tsegs = []
for a, b, text in read_srt(cfg['srt_corrected']):
    na, nb = to_new(a), to_new(b)
    if na is None or nb is None:  # 자막이 컷 경계에 걸치면 남은 쪽만
        pts = [x for x in (na, nb) if x is not None]
        if not pts:
            continue
        na, nb = (pts[0], pts[0] + max(0.3, b - a)) if na is not None else (max(0, pts[0] - (b - a)), pts[0])
    if nb - na < 0.2:
        continue
    m = copy.deepcopy(tmat0); m['id'] = uid(); set_text(m, text)
    mats['texts'].append(m)
    s = copy.deepcopy(tseg0)
    s.update(id=uid(), material_id=m['id'], target_timerange={'start': round(na * 1e6), 'duration': round((nb - na) * 1e6)})
    refs = []
    for r in tseg0['extra_material_refs']:
        k, x = bi[r]; x = copy.deepcopy(x); x['id'] = uid(); mats[k].append(x); refs.append(x['id'])
    s['extra_material_refs'] = refs
    tsegs.append(s)
# 같은 트랙 겹침 정리
tsegs.sort(key=lambda s: s['target_timerange']['start'])
for x, y in zip(tsegs, tsegs[1:]):
    xs, ys = x['target_timerange']['start'], y['target_timerange']['start']
    if xs + x['target_timerange']['duration'] > ys:
        if ys - xs < 100000:  # 거의 같이 시작하면 뒤 자막을 0.1초 늦춘다
            shift = xs + 100000 - ys
            y['target_timerange']['start'] += shift; y['target_timerange']['duration'] = max(100000, y['target_timerange']['duration'] - shift)
        x['target_timerange']['duration'] = y['target_timerange']['start'] - xs
ttrack['segments'] = tsegs
d['id'] = tid; d['duration'] = total
p.tid = tid; p.save()

meta_p = os.path.join(DST, 'draft_meta_info.json')
meta = json.load(open(meta_p, encoding='utf-8'))
meta.update(draft_fold_path=DST, draft_id=did, draft_name=NAME, tm_duration=total, tm_draft_create=now, tm_draft_modified=now)
json.dump(meta, open(meta_p, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
errs = validate(d)
print(f"완료: {DST}\n영상 조각 {len(vsegs)}개, 자막 {len(tsegs)}개, 길이 {fmt(total)} | 검증 오류: {errs or '없음'}")
print('캡컷을 다시 열면 목록에 자동으로 나타납니다.')
