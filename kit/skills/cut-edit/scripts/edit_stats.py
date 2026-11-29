#!/usr/bin/env python3
"""편집 통계와 자체 점검: 캡컷 프로젝트를 읽어 숫자로 요약하고, 사람이 보면 바로 걸릴 문제를 찾는다.

사용법: python3 edit_stats.py <프로젝트 이름> [--sheet out.jpg] [--profile profile.json]
  - 통계(길이, 컷 리듬, 자막 밀도·스타일, 그래픽 비율, BGM·나레이션)를 출력한다.
  - 점검: 너무 짧은/긴 컷, 일정한 컷 리듬, 자막 과밀·겹침, 말 위에 깔린 BGM·나레이션, 없는 파일 등.
  - --sheet: 메인 타임라인을 컷별 대표 프레임 격자로 저장(사용자에게 넘기기 전에 직접 본다).
  - --profile: 지난 영상 프로필(compare_edit.py가 만든 JSON)과 숫자를 나란히 보여 준다.
읽기 전용(프로젝트를 바꾸지 않는다). 캡컷이 켜져 있어도 된다.
"""
import json, os, statistics, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from capcut_lib import Project, fmt, nfc, validate

GRAPHIC = ('Chapter', 'YsShow', 'YsRoute', 'PlaceTag', 'TourTag', 'Show', 'Route')


def is_graphic(name):
    n = nfc(os.path.basename(name))
    return n.startswith(GRAPHIC) or n.endswith('.mov')


def summarize(name):
    p = Project(name); d = p.d; bi = p.by_id()
    total = d['duration'] / 1e6
    tracks = d['tracks']
    main = p.main_video()
    foot, gfx = [], []
    for s in main['segments']:
        m = bi[s['material_id']][1]
        row = dict(t=s['target_timerange']['start'] / 1e6, dur=s['target_timerange']['duration'] / 1e6,
                   file=nfc(os.path.basename(m['path'])), path=m['path'], src=s['source_timerange']['start'] / 1e6,
                   src_dur=s['source_timerange']['duration'] / 1e6)
        (gfx if is_graphic(m['path']) else foot).append(row)
    durs = [r['dur'] for r in foot]
    subs_t = p.main_subs()
    subs = []
    if subs_t:
        for s in subs_t['segments']:
            m = bi[s['material_id']][1]
            subs.append(dict(t=s['target_timerange']['start'] / 1e6, dur=s['target_timerange']['duration'] / 1e6,
                             text=json.loads(m['content'])['text'], flag=m.get('check_flag'), size=m.get('font_size'),
                             bg=m.get('background_alpha'), y=round(s['clip']['transform']['y'], 2)))
    side = []
    for t in tracks:
        if t is main or t is subs_t:
            continue
        side.append(dict(type=t['type'], name=t.get('name') or '', n=len(t['segments']),
                         sec=round(sum(s['target_timerange']['duration'] for s in t['segments']) / 1e6, 1),
                         segs=[(s['target_timerange']['start'] / 1e6, s['target_timerange']['duration'] / 1e6) for s in t['segments']]))
    eff = 0
    for s in main['segments']:
        eff += sum(1 for r in s['extra_material_refs'] if r in bi and bi[r][0] == 'effects')
    marks = (p.mats.get('time_marks') or [{}])[0].get('mark_items', []) if p.mats.get('time_marks') else []
    sub_sec = sum(s['dur'] for s in subs)
    first = subs[0] if subs else {}
    return dict(name=name, total_sec=round(total, 1), footage_clips=len(foot), graphics=len(gfx), graphics_sec=round(sum(r['dur'] for r in gfx), 1),
                clip_avg=round(statistics.mean(durs), 2) if durs else 0, clip_median=round(statistics.median(durs), 2) if durs else 0,
                clip_short_avg=round(statistics.mean([x for x in durs if x <= 15]), 2) if [x for x in durs if x <= 15] else 0, talk_clips_over15=len([x for x in durs if x > 15]),
                clip_min=round(min(durs), 2) if durs else 0, clip_max=round(max(durs), 2) if durs else 0,
                subs=len(subs), subs_per_min=round(len(subs) / (total / 60), 1) if total else 0, sub_chars_avg=round(statistics.mean([len(s['text']) for s in subs]), 1) if subs else 0,
                sub_cover=round(sub_sec / total, 2) if total else 0,
                sub_style=dict(check_flag=first.get('flag'), size=first.get('size'), bg_alpha=round(first['bg'], 2) if first.get('bg') is not None else None, y=first.get('y')),
                chapters=len(marks), effects_per_clip=round(eff / max(1, len(main['segments'])), 1),
                side_tracks=[{k: v for k, v in s.items() if k != 'segs'} for s in side],
                _foot=foot, _gfx=gfx, _subs=subs, _side=side, _project=p)


def checks(S):
    out = []
    foot, subs, side = S['_foot'], S['_subs'], S['_side']
    for r in foot:
        if r['dur'] < 1.0:
            out.append(f"컷이 너무 짧음({r['dur']:.1f}초): {fmt(r['t'] * 1e6)} {r['file']}")
    runs, cur = [], [foot[0]] if foot else []
    for r in foot[1:]:
        if abs(r['dur'] - cur[-1]['dur']) < 0.15 and 3 <= r['dur'] <= 6:
            cur.append(r)
        else:
            runs.append(cur); cur = [r]
    runs.append(cur)
    for c in runs:
        if len(c) >= 5:
            out.append(f"컷 길이가 {len(c)}개 연속 거의 같음(≈{c[0]['dur']:.1f}초): {fmt(c[0]['t'] * 1e6)}부터 — 일정한 리듬은 단조로워 보인다")
    cov = [(s['t'], s['t'] + s['dur']) for s in subs]
    over = [(s['t'], s['t'] + s['dur']) for t in side if t['type'] in ('video', 'text') for s in [dict(t=a, dur=b) for a, b in t['segs']]]
    for r in foot:
        if r['dur'] >= 12 and not any(a < r['t'] + r['dur'] and b > r['t'] for a, b in cov + over):
            out.append(f"{r['dur']:.0f}초 컷에 자막·그래픽이 없음: {fmt(r['t'] * 1e6)} {r['file']} (말 없는 긴 장면)")
    for s in subs:
        if len(s['text']) > 34:
            out.append(f"자막이 김({len(s['text'])}자): {fmt(s['t'] * 1e6)} {s['text'][:20]}…")
        if s['dur'] < 0.8:
            out.append(f"자막이 {s['dur']:.1f}초만 보임: {fmt(s['t'] * 1e6)} {s['text'][:20]}")
    styles = {(s['flag'], s['size'], round(s['bg'] or 0, 2), s['y']) for s in subs}
    if len(styles) > 1:
        out.append(f'자막 스타일이 한 가지가 아님: {sorted(styles, key=str)[:4]}')
    talk = [(s['t'] - 0.3, s['t'] + s['dur'] + 0.2) for s in subs]
    for t in side:
        if t['type'] == 'audio':
            for a, dur in t['segs']:
                n = sum(1 for x, y in talk if x < a + dur and y > a)
                if n:
                    kind = '나레이션' if '나레이션' in t['name'] else 'BGM'
                    out.append(f"{kind} 구간({fmt(a * 1e6)}부터 {dur:.0f}초) 안에 자막 {n}개 — 말하는 자막이면 소리를 가리니 확인, 해설 자막이면 무방")
    for r in S['_foot'] + S['_gfx']:
        if not os.path.exists(r['path']):
            out.append(f"파일 없음: {r['path']}")
    out += [f'구조 오류: {e}' for e in validate(S['_project'].d)]
    return out


def sheet(S, path, n=48):
    rows = S['_foot'] + S['_gfx']
    rows.sort(key=lambda r: r['t'])
    step = max(1, len(rows) // n)
    pick = rows[::step][:n]
    tmp = tempfile.mkdtemp(prefix='sheet_')
    for i, r in enumerate(pick):
        ss = r['src'] + r['src_dur'] / 2
        subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-ss', f'{ss:.2f}', '-i', r['path'], '-frames:v', '1',
                        '-vf', 'scale=320:180:force_original_aspect_ratio=decrease,pad=320:180:(ow-iw)/2:(oh-ih)/2,setsar=1',
                        os.path.join(tmp, f'f{i:03d}.jpg')])
    cols = 6
    rowsn = (len(pick) + cols - 1) // cols
    subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-framerate', '1', '-i', os.path.join(tmp, 'f%03d.jpg'),
                    '-vf', f'tile={cols}x{rowsn}:padding=4:color=black', '-frames:v', '1', path])
    idx = [f"{i:02d} {fmt(r['t'] * 1e6)} {r['file']}" for i, r in enumerate(pick)]
    open(os.path.splitext(path)[0] + '_목록.txt', 'w', encoding='utf-8').write('\n'.join(idx))
    return len(pick)


if __name__ == '__main__':
    args = sys.argv[1:]
    name = args[0]
    opt = dict(zip([a for a in args[1:] if a.startswith('--')], [a for a in args[1:] if not a.startswith('--')]))
    S = summarize(name)
    pub = {k: v for k, v in S.items() if not k.startswith('_')}
    print(json.dumps(pub, ensure_ascii=False, indent=1))
    if '--profile' in opt and os.path.exists(opt['--profile']):
        P = json.load(open(opt['--profile'], encoding='utf-8'))
        print('\n--- 지난 영상 프로필과 비교(현재 / 프로필)')
        for k in ('clip_avg', 'clip_short_avg', 'clip_median', 'subs_per_min', 'sub_chars_avg', 'sub_cover', 'graphics', 'total_sec'):
            if k in P:
                print(f'{k}: {pub.get(k)} / {P[k]}')
    ck = checks(S)
    print('\n--- 점검', f'({len(ck)}건)' if ck else '(문제 없음)')
    for c in ck:
        print('·', c)
    if '--sheet' in opt:
        print('\n격자 저장:', opt['--sheet'], f"({sheet(S, opt['--sheet'])}장면)")
