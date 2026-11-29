#!/usr/bin/env python3
"""2단계 컷 계획: 내용 컷 + 쉼 줄이기 → 남길 구간(keep_segments.json) + 컷목록.md

설정(cutedit.json):
  content_cuts: [[MP3시작, MP3끝, "이유"], ...]   (Claude가 자막을 읽고 판단, 사용자 승인 후)
  fixed: [초, ...]                                 (파형을 보고 직접 맞춘 경계 - 무음 보정 안 함)
  pause_min(0.8), pause_keep(0.2), sil_db(-38)
경계는 근처 무음으로 보정하고 영상 프레임 경계(29.97fps)에 맞춘다.
사용법: python3 plan_cuts.py [cutedit.json] [--check]
  --check: 내용 컷 경계마다 50ms 말소리 지도 출력 + 앞뒤 화면 캡처(work_dir/cutcheck/*.jpg 격자)
"""
import json, os, pickle, subprocess, sys
sys.path.insert(0, os.path.dirname(__file__))
from capcut_lib import load_config, read_srt

args = [a for a in sys.argv[1:] if not a.startswith('--')]
cfg = load_config(args[0] if args else None)
W = cfg['work_dir']
OFFSET = cfg['offset']
FRAME = cfg.get('frame', 1001 / 30000)
PAUSE_MIN, PAUSE_KEEP, SIL_DB = cfg.get('pause_min', 0.8), cfg.get('pause_keep', 0.2), cfg.get('sil_db', -38)
FIXED = set(cfg.get('fixed', []))
db = pickle.load(open(os.path.join(W, 'envelope.pkl'), 'rb'))
END = len(db) / 100


def level(t):
    i = int(t * 100); w = db[max(i - 2, 0):i + 3]
    return max(w) if w else -100


def snap(t, rad=0.2):
    best_t, best = t, level(t)
    for k in range(-int(rad * 100), int(rad * 100) + 1):
        if level(t + k / 100) < best:
            best, best_t = level(t + k / 100), t + k / 100
    return best_t


cuts = []
for a, b, note in cfg.get('content_cuts', []):
    cuts.append((a if a in FIXED or a <= 0 else snap(a), b if b in FIXED or b >= END else snap(b), '내용', note))
srt = read_srt(cfg['srt'])
for (_, e, _), (s, _, _) in zip(srt, srt[1:]):  # 자막 사이 쉼: 실제로 조용한 곳만
    if s - e >= PAUSE_MIN:
        lo, hi = e + PAUSE_KEEP, s - PAUSE_KEEP
        if max(db[int(lo * 100) - 10:int(hi * 100) + 10] or [-100]) < -30:
            cuts.append((lo, hi, '쉼', f"{s - e:.1f}초 쉼 → {2 * PAUSE_KEEP:.1f}초"))
run = None
for i in range(len(db) + 1):  # 자막 안쪽에 숨은 무음
    quiet = i < len(db) and max(db[max(i - 2, 0):i + 3]) < SIL_DB
    if quiet and run is None:
        run = i
    elif not quiet and run is not None:
        a, b = run / 100, i / 100; run = None
        if b - a >= PAUSE_MIN:
            cuts.append((a + PAUSE_KEEP, b - PAUSE_KEEP, '쉼', f"{b - a:.1f}초 무음 → {2 * PAUSE_KEEP:.1f}초"))

cuts.sort(); merged = []
for a, b, k, n in cuts:
    if b - a < 0.15:
        continue
    if merged and a <= merged[-1][1] + 0.05:
        m = merged[-1]
        if b > m[1]:
            merged[-1] = (m[0], b, m[2] if m[2] == '내용' else k, m[3] if m[2] == '내용' else n)
    else:
        merged.append((a, b, k, n))

fr = lambda t: round((t + OFFSET) / FRAME) * FRAME  # MP3 시각 → 영상 프레임 경계
keep, pos = [], 0.0
for a, b, _, _ in merged:
    if a - pos > 0.3:
        keep.append((fr(pos), fr(a)))
    pos = max(pos, b)
if END - pos > 0.3:
    keep.append((fr(pos), fr(END)))
json.dump([[round(a, 6), round(b, 6)] for a, b in keep], open(os.path.join(W, 'keep_segments.json'), 'w'))

bad = [round(t - OFFSET, 2) for a, b in keep for t in (a, b) if 0.5 < t - OFFSET < END - 0.5 and level(t - OFFSET) > -30]
total = sum(b - a for a, b in keep)
m2 = lambda t: f"{int(t // 60)}:{t % 60:04.1f}"
content = [c for c in merged if c[2] == '내용']; pauses = [c for c in merged if c[2] == '쉼']
with open(os.path.join(W, '컷목록.md'), 'w', encoding='utf-8') as f:
    f.write(f"# 컷 목록 (MP3/자막 기준 시각)\n\n- 원본 {m2(END)} → 편집본 **{m2(total)}** (총 {END - total:.1f}초 제거)\n"
            f"- 영상 시각 = MP3 시각 + {OFFSET}초\n- 내용 컷 {len(content)}곳 / 쉼 줄이기 {len(pauses)}곳\n\n"
            "## 내용 컷\n\n| # | 제거 구간 | 길이 | 이유 |\n|---|---|---|---|\n")
    for i, (a, b, _, n) in enumerate(content, 1):
        f.write(f"| K{i} | {m2(a)} ~ {m2(b)} | {b - a:.1f}s | {n} |\n")
    f.write("\n## 쉼 줄이기\n\n| 제거 구간 | 길이 | 비고 |\n|---|---|---|\n")
    for a, b, _, n in pauses:
        f.write(f"| {m2(a)} ~ {m2(b)} | {b - a:.1f}s | {n} |\n")
print(f"남길 구간 {len(keep)}개, 편집본 {total:.1f}초 (제거 {END - total:.1f}초), 내용 컷 {len(content)}, 쉼 {len(pauses)}")
print('말소리 위에 걸친 경계(파형 확인 필요, MP3 초):', bad or '없음')

if '--check' in sys.argv:
    def smap(a, b):
        return ''.join('_' if max(db[i:i + 5]) < SIL_DB else ('.' if max(db[i:i + 5]) < -30 else '#') for i in range(int(a * 100), int(b * 100), 5))
    print('\n경계 말소리 지도 (_무음 .약함 #말소리, 50ms 단위, 경계는 왼쪽 20칸째/오른쪽 12칸째)')
    cd = os.path.join(W, 'cutcheck'); os.makedirs(cd, exist_ok=True)
    for i, (a, b, _, n) in enumerate(content, 1):
        print(f"K{i} {m2(a)}: {smap(a - 1, a + 0.6)}  |  {m2(b)}: {smap(b - 0.6, b + 1)}  {n[:30]}")
        for tag, t in (('a', a - 0.15), ('b', b + 0.15)):
            subprocess.run(['ffmpeg', '-nostdin', '-hide_banner', '-loglevel', 'error', '-y', '-ss', f'{t + OFFSET:.3f}', '-i', cfg['video'],
                            '-map', '0:v:0', '-frames:v', '1', '-vf', 'scale=360:-1', '-q:v', '5', os.path.join(cd, f'{i:02d}_{tag}.jpg')])
    for g in range(0, len(content), 8):
        files = [os.path.join(cd, f'{i:02d}_{t}.jpg') for i in range(g + 1, min(g + 9, len(content) + 1)) for t in 'ab']
        inputs = sum([['-i', f] for f in files], [])
        n = len(files); cols = 4; rows = -(-n // cols)
        layout = '|'.join(f"{'+'.join(['w0'] * (k % cols)) or '0'}_{'+'.join(['h0'] * (k // cols)) or '0'}" for k in range(n))
        subprocess.run(['ffmpeg', '-nostdin', '-hide_banner', '-loglevel', 'error', '-y', *inputs, '-filter_complex',
                        f"xstack=inputs={n}:layout={layout}:fill=white", os.path.join(cd, f'grid_{g // 8 + 1}.jpg')])
    print('앞뒤 화면 격자:', cd, '(한 줄에 컷 2개: 직전|직후 직전|직후)')
