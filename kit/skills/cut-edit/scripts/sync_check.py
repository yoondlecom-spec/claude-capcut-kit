#!/usr/bin/env python3
"""효과음 싱크 검사(읽기 전용): 효과음이 화면 움직임보다 얼마나 빠르거나 늦은지 재서, 허용 오차(기본 0.1초)를 넘는 곳을 알려 준다.
캡컷 프로젝트는 바꾸지 않는다(캡컷이 켜져 있어도 된다).

보는 것 두 가지:
 ① 챕터 영상(`/remotion/chapters/` 경로, 효과음이 영상 파일 안에 들어 있음): 파일 앞 1.5초에서
    소리가 처음 커지는 시각 − 화면이 처음 바뀌는 시각.
 ② 따로 올린 짧은 오디오 조각(4초 이하, BGM 트랙 제외): 소리가 커지는 시각 − 가장 가까운(±1초) 그래픽 시작 시각.

사용법: python -X utf8 sync_check.py <프로젝트 이름> [--tol 0.1] [--json]
종료 코드: 허용 오차를 넘는 곳이 있으면 1, 없으면 0.

한계: "소리가 처음 커지는 시각"은 음량 변화로 잡으므로 앞에 작은 소리(공기 소리 등)가 깔린 파일은 늦게 잡힐 수 있다.
의도해서 효과음을 늦춘 경우(제목이 뜬 뒤 "띵")는 경고가 떠도 정상일 수 있다 — 그때는 보고서에 이유를 적는다.
기준 출처: digitalsamba/claude-code-video-toolkit sync_check(0.1초 초과 = 실패).
"""
import argparse, array, json, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from capcut_lib import Project, fmt, nfc

ap = argparse.ArgumentParser()
ap.add_argument('name')
ap.add_argument('--tol', type=float, default=0.1)
ap.add_argument('--json', action='store_true')
A = ap.parse_args()
US = 1e6
WIN = 0.01   # 소리 창 10ms


def audio_onset(path, start=0.0, length=1.5):
    """start부터 length초 안에서 소리가 처음 뚜렷해지는 시각(초, start 기준). 소리가 없으면 None"""
    r = subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-ss', f'{max(0, start):.3f}', '-t', f'{length:.3f}', '-i', path,
                        '-vn', '-ac', '1', '-ar', '16000', '-f', 's16le', '-'], capture_output=True)
    a = array.array('h'); a.frombytes(r.stdout[:len(r.stdout) // 2 * 2])
    n = int(16000 * WIN)
    if len(a) < n * 3:
        return None
    rms = []
    for i in range(0, len(a) - n, n):
        seg = a[i:i + n]
        rms.append((sum(v * v for v in seg) / n) ** 0.5)
    peak = max(rms)
    if peak < 150:   # 거의 무음
        return None
    thr = max(150.0, peak * 0.2)
    for k, v in enumerate(rms):
        if v >= thr:
            return k * WIN
    return None


def visual_onset(path, length=1.5, thr=2.5):
    """첫 프레임과 평균 밝기 차가 thr 이상이 되는 첫 시각(초). 변화가 없으면 None"""
    r = subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-t', f'{length:.3f}', '-i', path, '-an',
                        '-vf', 'fps=30,scale=64:36,format=gray', '-f', 'rawvideo', '-'], capture_output=True)
    fr = 64 * 36
    data = r.stdout
    nfr = len(data) // fr
    if nfr < 3:
        return None
    f0 = data[:fr]
    for i in range(1, nfr):
        cur = data[i * fr:(i + 1) * fr]
        if sum(abs(x - y) for x, y in zip(f0, cur)) / fr >= thr:
            return i / 30.0
    return None


p = Project(A.name)
bi = p.by_id()
rows = []   # (상태, 종류, 위치, 내용)
norm = lambda s: nfc(s).replace('\\', '/')

# ① 챕터 영상 안의 효과음
main = p.main_video()
for s in sorted(main['segments'], key=lambda s: s['target_timerange']['start']):
    m = bi[s['material_id']][1]
    path = norm(m.get('path', ''))
    if '/remotion/chapters/' not in path:
        continue
    where = f'{fmt(s["target_timerange"]["start"])} {os.path.basename(path)}'
    if not os.path.exists(path):
        rows.append(('WARN', '챕터', where, '파일이 없어 검사하지 못함')); continue
    ao = audio_onset(path, s['source_timerange']['start'] / US)
    vo = visual_onset(path)
    if ao is None:
        rows.append(('WARN', '챕터', where, '효과음(소리)이 앞 1.5초 안에 없음')); continue
    if vo is None:
        rows.append(('INFO', '챕터', where, f'화면 변화를 못 잡아 비교 생략(소리 시작 {ao:.2f}초)')); continue
    off = ao - vo
    rows.append(('PASS' if abs(off) <= A.tol else 'WARN', '챕터', where,
                 f'소리 {ao:.2f}초 / 화면 {vo:.2f}초 → 차이 {off:+.2f}초' + ('' if abs(off) <= A.tol else (' (소리가 늦음)' if off > 0 else ' (소리가 앞섬)'))))

# ② 따로 올린 짧은 오디오 조각 ↔ 그래픽 시작
ovs = []
for t in p.d['tracks']:
    if t['type'] == 'video' and t is not main:
        for s in t['segments']:
            ovs.append(s['target_timerange']['start'])
for t in p.d['tracks']:
    if t['type'] != 'audio' or (t.get('name') or '') == 'BGM':
        continue
    for s in t['segments']:
        dur = s['target_timerange']['duration'] / US
        if dur > 4.0:
            continue
        m = bi[s['material_id']][1]
        path = norm(m.get('path', ''))
        if not os.path.exists(path):
            continue
        sp = s.get('speed', 1.0) or 1.0
        ao = audio_onset(path, s['source_timerange']['start'] / US, min(1.5, dur * sp))
        if ao is None:
            continue
        sound_t = s['target_timerange']['start'] + ao / sp * US
        near = min(ovs, key=lambda o: abs(o - sound_t), default=None)
        where = f'{fmt(s["target_timerange"]["start"])} {os.path.basename(path)}'
        if near is None or abs(near - sound_t) > 1.0 * US:
            rows.append(('INFO', '효과음', where, '±1초 안에 그래픽이 없어 비교 생략'))
            continue
        off = (sound_t - near) / US
        rows.append(('PASS' if abs(off) <= A.tol else 'WARN', '효과음', where,
                     f'소리 {fmt(sound_t)} / 그래픽 시작 {fmt(near)} → 차이 {off:+.2f}초' + ('' if abs(off) <= A.tol else (' (소리가 늦음)' if off > 0 else ' (소리가 앞섬)'))))

n_warn = sum(1 for r in rows if r[0] == 'WARN')
if A.json:
    print(json.dumps(dict(project=A.name, tol=A.tol, rows=rows, warn=n_warn), ensure_ascii=False, indent=1))
else:
    print(f'효과음 싱크 검사: {A.name} (허용 ±{A.tol:.2f}초)')
    if not rows:
        print('[INFO] 검사할 챕터 영상·짧은 효과음 조각이 없다')
    for st, kind, where, tx in rows:
        print(f'[{st}] {kind} {where}: {tx}')
    print('→ ' + (f'허용 오차를 넘는 곳 {n_warn}곳' if n_warn else '문제 없음'))
sys.exit(1 if n_warn else 0)
