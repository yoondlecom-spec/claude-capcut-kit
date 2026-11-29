#!/usr/bin/env python3
"""챕터 구분 영상(화면 전체, 효과음 포함)을 메인 영상 클립 사이에 끼워 넣는다.

설정 chapters: [[MP3시각, "제목", "첫 문구"], ...]  - 첫 문구로 경계를 찾는다(먼저 subs.py resegment로 그 앞에서 자막이 끊기게).
  plan   : 넣을 위치 계산 → work_dir/chapter_points.json, 배경용 다음 장면 캡처(~/remotion-cards/public/bg_chNN.jpg)
  insert : work_dir/remotion/chapters_full/ChapterNN.mp4를 넣는다. 그 뒤 모든 트랙을 영상 길이만큼 민다.
           챕터 자리에 걸친 정보 카드·PIP는 챕터 직전에 끝나도록 앞당긴다.
사용법: python3 chapters.py <plan|insert> [cutedit.json]   (insert는 캡컷 종료 필요)
"""
import copy, json, os, subprocess, sys
sys.path.insert(0, os.path.dirname(__file__))
from capcut_lib import Project, load_config, require_closed, uid, validate, fmt

cmd = sys.argv[1]
cfg = load_config(sys.argv[2] if len(sys.argv) > 2 else None)
CLIP_US = round(cfg.get('chapter_seconds', 2.5) * 1e6)
p = Project(cfg['project_name'])
mats = p.mats
tgt = lambda s: s['target_timerange']['start']
end = lambda s: s['target_timerange']['start'] + s['target_timerange']['duration']
main_v = p.main_video()
subs = sorted(p.main_subs()['segments'], key=tgt)
texts = {x['id']: json.loads(x['content'])['text'] for x in mats['texts']}
overlays = [s for t in p.d['tracks'] if t['type'] == 'video' and t is not main_v for s in t['segments']]
pts_path = os.path.join(cfg['work_dir'], 'chapter_points.json')

if cmd == 'plan':
    points = []
    for n, ch in enumerate(cfg['chapters'], 1):
        mp3, title = ch[0], ch[1]; cue = ch[2] if len(ch) > 2 else None
        t = p.source_to_timeline(round((mp3 + cfg['offset']) * 1e6))
        cand = [i for i, s in enumerate(subs) if (cue and texts[s['material_id']].startswith(cue) and abs(tgt(s) - t) < 6e6)]
        i = min(cand, key=lambda i: abs(tgt(subs[i]) - t)) if cand else next(i for i, s in enumerate(subs) if tgt(s) >= t - 300000)
        prev_end = end(subs[i - 1]) if i else 0
        at = (prev_end + tgt(subs[i])) // 2 if tgt(subs[i]) > prev_end else tgt(subs[i])
        src = p.timeline_to_source(min(at + 100000, end(main_v['segments'][-1]) - 1))
        points.append({'num': f'{n:02d}', 'title': title, 'at': at, 'source': src})
        print(f"{n:02d} {title:16} {fmt(at)} 앞 → 다음 자막: {texts[subs[i]['material_id']][:24]}{'' if cand else '  (첫 문구 못 찾음 - 시각 기준)'}")
        bg = os.path.expanduser(f'~/remotion-cards/public/bg_ch{n:02d}.jpg')
        subprocess.run(['ffmpeg', '-nostdin', '-hide_banner', '-loglevel', 'error', '-y', '-ss', f'{src / 1e6 + 0.3:.3f}', '-i', cfg['video'],
                        '-map', '0:v:0', '-frames:v', '1', '-vf', 'scale=1920:-1', '-q:v', '3', bg], check=True)
    json.dump(points, open(pts_path, 'w'), ensure_ascii=False, indent=1)
    sys.exit(0)

require_closed()
points = json.load(open(pts_path))
print('백업:', p.backup('챕터넣기전', cfg['work_dir']))
tmpl_seg = next(s for s in main_v['segments'] if s.get('speed', 1.0) == 1.0)
tmpl_mat = p.by_id()[tmpl_seg['material_id']][1]
for pt in sorted(points, key=lambda x: -x['at']):  # 뒤에서부터 넣어야 앞 위치가 안 바뀐다
    P = pt['at']
    for o in overlays:
        if tgt(o) < P < end(o):
            o['target_timerange']['start'] = P - o['target_timerange']['duration']; print('  걸친 카드 앞당김 →', fmt(tgt(o)))
    for t in p.d['tracks']:
        for s in t['segments']:
            if tgt(s) >= P:
                s['target_timerange']['start'] += CLIP_US
    for g in mats.get('time_marks') or []:
        for it in g.get('mark_items', []):
            if it['time_range']['start'] >= P:
                it['time_range']['start'] += CLIP_US
    for s in list(main_v['segments']):
        if tgt(s) < P < end(s):
            cut = P - tgt(s); sp = s.get('speed', 1.0)
            tail = copy.deepcopy(s); tail['id'] = uid(); tail['extra_material_refs'] = p.clone_refs(s)
            tail['source_timerange'] = {'start': s['source_timerange']['start'] + round(cut * sp), 'duration': s['source_timerange']['duration'] - round(cut * sp)}
            tail['target_timerange'] = {'start': P + CLIP_US, 'duration': s['target_timerange']['duration'] - cut}
            s['target_timerange']['duration'] = cut; s['source_timerange']['duration'] = round(cut * sp)
            main_v['segments'].append(tail)
    path = os.path.join(cfg['work_dir'], 'remotion', 'chapters_full', f"Chapter{pt['num']}.mp4")
    mat = copy.deepcopy(tmpl_mat)
    mat.update(id=uid(), path=path, material_name=os.path.basename(path), duration=CLIP_US, width=1920, height=1080, has_audio=True)
    mats['videos'].append(mat)
    seg = copy.deepcopy(tmpl_seg)
    seg.update(id=uid(), material_id=mat['id'], volume=1.0, speed=1.0, source_timerange={'start': 0, 'duration': CLIP_US},
               target_timerange={'start': P, 'duration': CLIP_US})
    seg['clip'] = {'scale': {'x': 1.0, 'y': 1.0}, 'rotation': 0.0, 'transform': {'x': 0.0, 'y': 0.0}, 'flip': {'vertical': False, 'horizontal': False}, 'alpha': 1.0}
    seg['extra_material_refs'] = p.clone_refs(tmpl_seg)
    main_v['segments'].append(seg)
    print(f"{pt['num']} {pt['title']} → {fmt(P)}")
for t in p.d['tracks']:
    t['segments'].sort(key=tgt)
p.d['duration'] += CLIP_US * len(points)
p.save()
print('검증 오류:', validate(p.d) or '없음', '| 전체 길이', fmt(p.d['duration']))
