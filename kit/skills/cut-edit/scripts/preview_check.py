#!/usr/bin/env python3
"""미리보기 검증: 캡컷 초안을 읽어 저해상도 미리보기 영상을 ffmpeg로 만들고, 사람이 보기 전에 내가 먼저 보고 듣는 대신 확인표·숫자로 점검한다.

사용법: python3 preview_check.py <프로젝트 이름> [--work <output 폴더>] [--width 640] [--workers 4]
                                [--from 초] [--to 초] [--reuse]
  --from/--to : 편집본 시각(초) 범위만 검사(범위에 걸친 조각 전체를 쓴다). 긴 영상의 일부만 고쳤을 때.
  --reuse     : 이미 만든 미리보기(work/미리보기/<프로젝트>/)를 다시 쓰고 분석만 한다.
출력(work/미리보기/<프로젝트>/):
  미리보기.mp4        초안 구조 그대로(메인 클립·배속·볼륨·줌 + 그래픽 겹치기 + 자막 + 오디오 트랙) 저해상도 영상
  컷경계_N.jpg        컷마다 앞·뒤 프레임 쌍(점프 정도 숫자 포함)
  전체_격자.jpg       영상 전체를 일정 간격으로 뽑은 프레임(자막이 얹힌 모습)
  미리보기검증.md/.json  길이·음량·조각별 소리 차이·말/자막 어긋남·검은 화면·컷 소리 튐
반영하지 않는 것(읽기 전용 근사): 캡컷의 색보정·필터·전환·효과·키프레임·페이드·BGM 음량 곡선, 자막 글꼴 모양.
캡컷 프로젝트는 바꾸지 않는다(읽기 전용). 캡컷이 켜져 있어도 된다.
"""
import argparse, array, json, os, re, shutil, statistics, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from capcut_lib import Project, fmt, nfc
from PIL import Image, ImageDraw, ImageFont

ap = argparse.ArgumentParser()
ap.add_argument('name')
ap.add_argument('--work', default=os.environ.get('CUTEDIT_WORK') or os.path.join(os.getcwd(), 'output'))  # 기본값: 현재 폴더의 output
ap.add_argument('--width', type=int, default=640)
ap.add_argument('--workers', type=int, default=4)
ap.add_argument('--from', dest='t_from', type=float, default=None)
ap.add_argument('--to', dest='t_to', type=float, default=None)
ap.add_argument('--reuse', action='store_true')
A = ap.parse_args()

US = 1e6
FONTS = 'C:/Windows/Fonts'
KFONT = next((f for f in (f'{FONTS}/malgunbd.ttf', f'{FONTS}/malgun.ttf', '/System/Library/Fonts/AppleSDGothicNeo.ttc') if os.path.exists(f)), None)


def sh(cmd, cwd=None):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding='utf-8', errors='replace')
    return r.returncode, r.stdout, r.stderr


p = Project(A.name)
d = p.d
bi = p.by_id()
CW, CH = d.get('canvas_config', {}).get('width', 1920), d.get('canvas_config', {}).get('height', 1080)
W = A.width - A.width % 2
H = round(W * CH / CW / 2) * 2
OUT = os.path.join(A.work, '미리보기', A.name)
WK = os.path.join(OUT, '_work')
os.makedirs(WK, exist_ok=True)

main = p.main_video()
segs = sorted(main['segments'], key=lambda s: s['target_timerange']['start'])
t_from = (A.t_from or 0) * US
t_to = (A.t_to * US) if A.t_to else float('inf')
segs = [s for s in segs if s['target_timerange']['start'] + s['target_timerange']['duration'] > t_from and s['target_timerange']['start'] < t_to]
if not segs:
    sys.exit('범위에 조각이 없다')
T0 = segs[0]['target_timerange']['start']
T1 = segs[-1]['target_timerange']['start'] + segs[-1]['target_timerange']['duration']
rel = lambda us: (us - T0) / US   # 미리보기 안의 초
_audio_cache = {}


def has_audio(path):
    if path not in _audio_cache:
        c, o, e = sh(['ffprobe', '-v', 'error', '-select_streams', 'a:0', '-show_entries', 'stream=codec_type', '-of', 'csv=p=0', path])
        _audio_cache[path] = 'audio' in o
    return _audio_cache[path]


def atempo(sp):
    f = []
    while sp > 2.0:
        f.append('atempo=2.0'); sp /= 2.0
    while sp < 0.5:
        f.append('atempo=0.5'); sp /= 0.5
    f.append(f'atempo={sp:.4f}')
    return ','.join(f)


def mpath(seg):
    m = bi[seg['material_id']][1]
    return nfc(m.get('path', '')), m


def zoom_vf(seg):
    c = seg.get('clip') or {}
    sc = (c.get('scale') or {}).get('x', 1.0) or 1.0
    tx = (c.get('transform') or {}).get('x', 0.0)
    ty = (c.get('transform') or {}).get('y', 0.0)
    if sc > 1.001 or abs(tx) > 0.001 or abs(ty) > 0.001:
        sc = max(sc, 1.0)
        return (f",scale=iw*{sc:.4f}:ih*{sc:.4f},crop={W}:{H}:x='max(0,min(iw-{W},(iw-{W})/2-({tx})*{W}/2))'"
                f":y='max(0,min(ih-{H},(ih-{H})/2+({ty})*{H}/2))'")
    return ''


ENC = ['-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '30', '-pix_fmt', 'yuv420p', '-r', '30',
       '-c:a', 'aac', '-b:a', '96k', '-ar', '48000', '-ac', '2']


def render_seg(i):
    s = segs[i]
    out = os.path.join(WK, f'seg_{i:03d}.mp4')
    path, m = mpath(s)
    sp = s.get('speed', 1.0) or 1.0
    vol = s.get('volume', 1.0)
    a0 = s['source_timerange']['start'] / US
    sdur = s['source_timerange']['duration'] / US
    tl = s['target_timerange']['duration'] / US
    if not os.path.exists(path):
        return i, '파일 없음: ' + path
    photo = m.get('type') == 'photo' or path.lower().endswith(('.jpg', '.jpeg', '.png', '.heic'))
    cmd = ['ffmpeg', '-nostdin', '-v', 'error', '-y']
    if photo:
        cmd += ['-loop', '1', '-framerate', '30', '-t', f'{tl:.3f}', '-i', path]
    else:
        if sp >= 8:
            cmd += ['-skip_frame', 'nokey']
        cmd += ['-ss', f'{a0:.3f}', '-t', f'{sdur:.3f}', '-i', path]
    silent = photo or vol <= 0.001 or sp > 4 or not has_audio(path)
    vf = f'scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2,setsar=1,setpts=(PTS-STARTPTS)/{sp:.5f},fps=30{zoom_vf(s)}'
    if silent:
        cmd += ['-f', 'lavfi', '-t', f'{tl:.3f}', '-i', 'anullsrc=r=48000:cl=stereo', '-map', '0:v:0', '-map', '1:a:0', '-vf', vf]
    else:
        af = (atempo(sp) + ',' if abs(sp - 1) > 0.001 else '') + f'volume={vol:.4f},aresample=48000'
        cmd += ['-map', '0:v:0', '-map', '0:a:0', '-vf', vf, '-af', af]
    cmd += ENC + ['-t', f'{tl:.3f}', out]
    c, o, e = sh(cmd)
    return i, (None if c == 0 and os.path.exists(out) else e.strip()[-300:])


# ───────────────────────── 1. 조각 렌더 + 이어붙이기
atracks = []
for t in d['tracks']:
    if t['type'] == 'audio':
        for s in t['segments']:
            a, b = s['target_timerange']['start'], s['target_timerange']['start'] + s['target_timerange']['duration']
            path, m = mpath(s)
            if b > T0 and a < T1 and os.path.exists(path):
                atracks.append((s, path))
BASE = os.path.join(OUT, '_기본.mp4')
FINAL = os.path.join(OUT, '미리보기.mp4')
notes = []
if not (A.reuse and os.path.exists(FINAL)):
    print(f'조각 {len(segs)}개 렌더 중 ({W}x{H})…', flush=True)
    with ThreadPoolExecutor(A.workers) as ex:
        res = list(ex.map(render_seg, range(len(segs))))
    errs = [(i, e) for i, e in res if e]
    for i, e in errs:
        notes.append(f'조각 {i} 렌더 실패(건너뜀): {e}')
    ok = [i for i, e in res if not e]
    lst = os.path.join(WK, 'list.txt')
    with open(lst, 'w', encoding='utf-8') as f:
        for i in ok:
            f.write("file '" + os.path.join(WK, f'seg_{i:03d}.mp4').replace('\\', '/') + "'\n")
    c, o, e = sh(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy', BASE])
    if c != 0:
        sys.exit('이어붙이기 실패: ' + e[-300:])

    # ───────────────────────── 2. 그래픽 겹치기 + 자막 + 오디오 트랙
    vtracks = [t for t in d['tracks'] if t['type'] == 'video' and t is not main]
    ovs = []
    for t in vtracks:
        for s in t['segments']:
            a, b = s['target_timerange']['start'], s['target_timerange']['start'] + s['target_timerange']['duration']
            if b > T0 and a < T1:
                path, m = mpath(s)
                if os.path.exists(path):
                    ovs.append((s, path, m))
    # 자막 → ASS
    def hexcol(h, alpha=0.0):
        h = (h or '#ffffff').lstrip('#')
        r, g, b = h[0:2], h[2:4], h[4:6]
        return ('&H' + f'{int(alpha * 255):02X}{b}{g}{r}').upper()

    def ass_t(us):
        sec = max(0.0, (us - T0) / US)
        return f'{int(sec // 3600)}:{int(sec % 3600 // 60):02d}:{sec % 60:05.2f}'
    styles, events = [], []
    subs_main = p.main_subs()
    ttracks = [t for t in d['tracks'] if t['type'] == 'text']
    for ti, t in enumerate(ttracks):
        for s in t['segments']:
            a, b = s['target_timerange']['start'], s['target_timerange']['start'] + s['target_timerange']['duration']
            if b <= T0 or a >= T1:
                continue
            txt = (p.text_of(s) or '').replace('\n', '\\N')
            if not txt.strip():
                continue
            m = bi[s['material_id']][1]
            c = s.get('clip') or {}
            sc = (c.get('scale') or {}).get('y', 1.0) or 1.0
            ty = (c.get('transform') or {}).get('y', -0.8)
            tx = (c.get('transform') or {}).get('x', 0.0)
            px = max(10, round(H * (m.get('font_size', 15) * sc) / 100 * 1.15))
            sname = f'T{ti}_{px}_{m.get("text_color")}_{m.get("background_alpha")}'
            if sname not in [x[0] for x in styles]:
                boxa = 1.0 - (m.get('background_alpha') or 0)
                styles.append((sname, px, hexcol(m.get('text_color')), hexcol(m.get('background_color'), boxa) if (m.get('background_alpha') or 0) > 0 else '&H00000000'))
            x = W / 2 + tx * W / 2
            y = H / 2 - ty * H / 2
            events.append(f'Dialogue: {ti},{ass_t(max(a, T0))},{ass_t(min(b, T1))},{sname},,0,0,0,,{{\\an5\\pos({x:.0f},{y:.0f})}}{txt}')
    margin = round(W * 0.09)
    with open(os.path.join(OUT, '자막.ass'), 'w', encoding='utf-8-sig') as f:
        f.write(f'[Script Info]\nScriptType: v4.00+\nPlayResX: {W}\nPlayResY: {H}\nWrapStyle: 0\n\n[V4+ Styles]\n')
        f.write('Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding\n')
        for n, px, col, box in styles:
            f.write(f'Style: {n},Malgun Gothic,{px},{col},{col},{box},&H00000000,1,0,0,0,100,100,0,0,3,{max(2, px // 5)},0,5,{margin},{margin},0,1\n')
        f.write('\n[Events]\nFormat: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text\n' + '\n'.join(events) + '\n')

    cmd = ['ffmpeg', '-nostdin', '-v', 'error', '-y', '-i', BASE]
    fg = []
    cur = '0:v'
    for k, (s, path, m) in enumerate(ovs, 1):
        a = (s['target_timerange']['start'] - T0) / US
        dur = s['target_timerange']['duration'] / US
        src0 = s['source_timerange']['start'] / US
        photo = m.get('type') == 'photo' or path.lower().endswith(('.png', '.jpg', '.jpeg'))
        if photo:
            cmd += ['-loop', '1', '-framerate', '30']
        cmd += ['-i', path]
        c = s.get('clip') or {}
        sc = (c.get('scale') or {}).get('x', 1.0) or 1.0
        tx = (c.get('transform') or {}).get('x', 0.0)
        ty = (c.get('transform') or {}).get('y', 0.0)
        fg.append(f'[{k}:v]trim=start={src0:.3f}:duration={dur:.3f},setpts=PTS-STARTPTS+{max(a, 0):.3f}/TB,scale={round(W * sc)}:-2,format=rgba[o{k}]')
        fg.append(f"[{cur}][o{k}]overlay=x='(main_w-overlay_w)/2+({tx})*main_w/2':y='(main_h-overlay_h)/2-({ty})*main_h/2':eof_action=pass:enable='between(t,{max(a, 0):.3f},{max(a, 0) + dur:.3f})'[v{k}]")
        cur = f'v{k}'
    fg.append(f"[{cur}]ass=자막.ass:fontsdir='C\\:/Windows/Fonts'[vout]")
    n0 = len(ovs) + 1
    ains = []
    for j, (s, path) in enumerate(atracks):
        a = max((s['target_timerange']['start'] - T0) / US, 0)
        dur = s['target_timerange']['duration'] / US
        src0 = s['source_timerange']['start'] / US
        vol = s.get('volume', 1.0)
        sp = s.get('speed', 1.0) or 1.0
        cmd += ['-ss', f'{src0:.3f}', '-t', f'{dur * sp:.3f}', '-i', path]
        ms = round(a * 1000)
        fg.append(f'[{n0 + j}:a]{atempo(sp) + "," if abs(sp - 1) > 0.001 else ""}volume={vol:.4f},aresample=48000,aformat=channel_layouts=stereo,adelay={ms}|{ms}[a{j}]')
        ains.append(f'[a{j}]')
    if ains:
        fg.append('[0:a]' + ''.join(ains) + f'amix=inputs={len(ains) + 1}:normalize=0:duration=first[aout]')
        amap = '[aout]'
    else:
        amap = '0:a'
    fgf = os.path.join(OUT, '_필터.txt')
    open(fgf, 'w', encoding='utf-8').write(';\n'.join(fg))
    cmd += ['-/filter_complex', '_필터.txt', '-map', '[vout]', '-map', amap, '-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '28',
            '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '128k', '-ar', '48000', '-r', '30', FINAL]
    print(f'그래픽 {len(ovs)}개·오디오 트랙 {len(atracks)}개·자막 {len(events)}줄 합성 중…', flush=True)
    c, o, e = sh(cmd, cwd=OUT)
    if c != 0:
        notes.append('최종 합성 실패 — 자막·그래픽 없이 기본 영상만 사용: ' + e.strip()[-400:])
        shutil.copy(BASE, FINAL)

# ───────────────────────── 3. 점검
R = []   # (상태, 항목, 내용)
def row(st, item, txt): R.append((st, item, txt))

c, o, e = sh(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', FINAL])
dur_prev = float(o.strip() or 0)
dur_draft = (T1 - T0) / US
row('PASS' if abs(dur_prev - dur_draft) < 0.6 else 'WARN', '길이', f'초안 {fmt(T1 - T0)} / 미리보기 {dur_prev:.1f}초 (차이 {dur_prev - dur_draft:+.2f}초)')
for n in notes:
    row('WARN', '렌더', n)

# 전체 음량
c, o, e = sh(['ffmpeg', '-nostats', '-nostdin', '-i', FINAL, '-vn', '-af', 'ebur128=peak=true', '-f', 'null', '-'])
def pick(rx, txt):
    m = re.findall(rx, txt)
    return float(m[-1]) if m else None
LUFS = pick(r'I:\s+(-?[\d.]+) LUFS', e); LRA = pick(r'LRA:\s+([\d.]+) LU', e); TP = pick(r'Peak:\s+(-?[\d.]+) dBFS', e)
if LUFS is not None:
    st = 'PASS' if -20 <= LUFS <= -11 and (TP is None or TP <= -0.9) else 'WARN'
    row(st, '전체 음량', f'통합 {LUFS:.1f} LUFS(유튜브는 -14 부근이 기준, -20~-11이면 무난) · 범위 {LRA} LU · 최대 {TP} dBTP' + ('' if st == 'PASS' else ' — 너무 작거나 크거나 피크가 높음'))

# 조각별 음량(말하는 1배속 조각)
base_audio = BASE if os.path.exists(BASE) else FINAL
spoken = []
for i, s in enumerate(segs):
    sp = s.get('speed', 1.0) or 1.0
    dl = s['target_timerange']['duration'] / US
    if sp <= 2 and s.get('volume', 1.0) > 0.001 and dl >= 2.5 and has_audio(mpath(s)[0]):
        spoken.append((i, rel(s['target_timerange']['start']), dl))
def seg_loud(x):
    i, a, dl = x
    c, o, e = sh(['ffmpeg', '-nostats', '-nostdin', '-ss', f'{a:.3f}', '-t', f'{dl:.3f}', '-i', base_audio, '-vn', '-af', 'ebur128=peak=true', '-f', 'null', '-'])
    return i, pick(r'I:\s+(-?[\d.]+) LUFS', e), pick(r'Peak:\s+(-?[\d.]+) dBFS', e)
with ThreadPoolExecutor(A.workers) as ex:
    loud = list(ex.map(seg_loud, spoken))
vals = [v for _, v, _ in loud if v is not None and v > -60]
if vals:
    med = statistics.median(vals)
    odd = [(i, v) for i, v, _ in loud if v is not None and abs(v - med) > 4]
    quiet = [(i, v) for i, v, _ in loud if v is None or v < -45]
    clip = [(i, pk) for i, _, pk in loud if pk is not None and pk > -1.0]
    label = lambda i: f'조각{i}({fmt(segs[i]["target_timerange"]["start"])})'
    row('PASS' if not odd else 'WARN', '조각별 음량 차이', f'말하는 조각 {len(vals)}개 중앙값 {med:.1f} LUFS' +
        ('' if not odd else ' · 4 LU 넘게 다른 조각: ' + ', '.join(f'{label(i)} {v:.1f}' for i, v in odd[:8]) + ' → 클립 음량 보정'))
    row('PASS' if not quiet else 'WARN', '소리 없는 조각', '볼륨 켜진 말하는 조각에 소리 거의 없음 ' + (', '.join(label(i) for i, _ in quiet[:8]) if quiet else '없음'))
    row('PASS' if not clip else 'WARN', '소리 찌그러짐 위험', '조각 최대 피크 -1 dBFS 초과 ' + (', '.join(f'{label(i)} {pk:.1f}' for i, pk in clip[:6]) if clip else '없음'))

# 말(소리) 구간 추정 → 자막과 대조
c, o, e = sh(['ffmpeg', '-nostats', '-nostdin', '-i', base_audio, '-vn', '-af', 'silencedetect=n=-38dB:d=0.35', '-f', 'null', '-'])
sil = []
cur = None
for line in e.splitlines():
    m1 = re.search(r'silence_start:\s*(-?[\d.]+)', line); m2 = re.search(r'silence_end:\s*([\d.]+)', line)
    if m1: cur = max(0.0, float(m1.group(1)))
    if m2 and cur is not None: sil.append((cur, float(m2.group(1)))); cur = None
if cur is not None: sil.append((cur, dur_prev))
speech = []
for i, a, dl in spoken:
    pos = a
    for s0, s1 in sil:
        if s1 <= a or s0 >= a + dl: continue
        if s0 > pos: speech.append((pos, min(s0, a + dl)))
        pos = max(pos, s1)
    if pos < a + dl: speech.append((pos, a + dl))
speech = [(x, y) for x, y in speech if y - x >= 0.3]
subs = sorted(p.main_subs()['segments'], key=lambda s: s['target_timerange']['start'])
subs_r = [(rel(s['target_timerange']['start']), rel(s['target_timerange']['start'] + s['target_timerange']['duration']), p.text_of(s)) for s in subs
          if s['target_timerange']['start'] + s['target_timerange']['duration'] > T0 and s['target_timerange']['start'] < T1]
def ov(a0, a1, b0, b1): return max(0.0, min(a1, b1) - max(a0, b0))
nosub = []
for x, y in speech:
    if y - x < 1.5: continue
    cov = sum(ov(x, y, a, b) for a, b, _ in subs_r)
    if cov < 0.3 * (y - x): nosub.append((x, y))
nosnd = []
spoken_rng = [(a, a + dl) for _, a, dl in spoken]
for a, b, tx in subs_r:
    if not any(ov(a, b, x, y) > 0.2 for x, y in spoken_rng): continue   # 배속·무음 조각 위 자막(해설)은 제외
    sp_cov = sum(ov(a, b, x, y) for x, y in speech)
    if sp_cov < 0.35 * (b - a) and b - a >= 0.8: nosnd.append((a, b, tx))
ft = lambda x: fmt(x * US + T0)
row('PASS' if not nosub else 'WARN', '말 있는데 자막 없음', f'소리 있는 1.5초↑ 구간 {len([1 for x, y in speech if y - x >= 1.5])}곳 중 자막이 거의 없는 곳 {len(nosub)}곳' + ('' if not nosub else ': ' + ', '.join(f'{ft(x)}~{ft(y)}' for x, y in nosub[:10])))
row('PASS' if not nosnd else 'WARN', '자막은 있는데 소리 없음', f'말하는 조각의 자막 중 소리와 안 겹치는 곳 {len(nosnd)}곳' + ('' if not nosnd else ': ' + ', '.join(f'{ft(a)} "{tx[:14]}"' for a, b, tx in nosnd[:8]) + ' → 자막 시각 어긋남 의심'))


# 최종 믹스에서 피크가 -0.5 dBFS를 넘는 곳(소리 찌그러짐) — 어느 트랙 때문인지 시각으로 알려 준다
sh(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-i', FINAL, '-vn', '-af', 'astats=metadata=1:reset=1:length=0.25,ametadata=print:key=lavfi.astats.Overall.Peak_level:file=pk.txt', '-f', 'null', '-'], cwd=OUT)
hot, curt = [], None
pkf = os.path.join(OUT, 'pk.txt')
for line in (open(pkf, encoding='utf-8', errors='replace').read().splitlines() if os.path.exists(pkf) else []):
    m1 = re.search(r'pts_time:([\d.]+)', line); m2 = re.search(r'Peak_level=(-?[\d.]+)', line)
    if m1: curt = float(m1.group(1))
    if m2 and curt is not None and float(m2.group(1)) > -0.5:
        if hot and curt - hot[-1][1] < 2: hot[-1][1] = curt; hot[-1][2] = max(hot[-1][2], float(m2.group(1)))
        else: hot.append([curt, curt, float(m2.group(1))])
row('PASS' if not hot else 'WARN', '믹스 피크(0 dBFS 근처)', '최종 소리가 -0.5 dBFS를 넘는 곳 ' + ('없음' if not hot else f'{len(hot)}곳: ' + ', '.join(f'{ft(a)}~{ft(b)}(최대 {v:+.1f}dB)' for a, b, v in hot[:6]) + ' → 해당 구간 클립·음악 볼륨을 낮춘다'))
# 오디오 트랙(배경음·효과음)이 말보다 얼마나 큰지
if vals:
    def trk_loud(x):
        s, path = x
        a = max(rel(s['target_timerange']['start']), 0); dl = s['target_timerange']['duration'] / US
        c, o, e = sh(['ffmpeg', '-nostats', '-nostdin', '-ss', f'{a:.3f}', '-t', f'{dl:.3f}', '-i', FINAL, '-vn', '-af', 'ebur128=peak=true', '-f', 'null', '-'])
        return a, dl, pick(r'I:\s+(-?[\d.]+) LUFS', e)
    tl = [x for x in (trk_loud(t) for t in atracks[:12]) if x[2] is not None and x[1] >= 1.5]
    loudbg = [(a, dl, v) for a, dl, v in tl if v > med + 4]
    row('PASS' if not loudbg else 'WARN', '배경음 크기', f'오디오 트랙 {len(tl)}곳 중 말 중앙값({med:.1f})보다 4 LU 넘게 큰 곳 {len(loudbg)}곳' + ('' if not loudbg else ': ' + ', '.join(f'{ft(a)} {v:.1f}LUFS' for a, dl, v in loudbg[:5]) + ' → 음악 볼륨을 낮춘다(말과 겹치면 더 낮게)'))

# 검은 화면·멈춘 화면
c, o, e = sh(['ffmpeg', '-nostats', '-nostdin', '-i', BASE, '-an', '-vf', 'blackdetect=d=0.4:pic_th=0.97,freezedetect=n=-55dB:d=3', '-f', 'null', '-'])
blk = [(float(a), float(b)) for a, b in re.findall(r'black_start:([\d.]+)\s+black_end:([\d.]+)', e)]
frz = []
for line in e.splitlines():
    m1 = re.search(r'freeze_start:\s*([\d.]+)', line); m2 = re.search(r'freeze_duration:\s*([\d.]+)', line)
    if m1: frz.append([float(m1.group(1)), None])
    if m2 and frz: frz[-1][1] = float(m2.group(1))
frz = [(a, b) for a, b in frz if b]
row('PASS' if not blk else 'WARN', '검은 화면', ('없음' if not blk else ', '.join(f'{ft(a)}~{ft(b)}' for a, b in blk[:8])))
row('INFO', '멈춘 화면 3초↑', ('없음' if not frz else f'{len(frz)}곳 — ' + ', '.join(f'{ft(a)}(+{b:.0f}초)' for a, b in frz[:8]) + ' (고정 촬영·정지 장면이면 정상)'))

# ───────────────────────── 4. 컷 경계 프레임 쌍 + 점프 정도 + 소리 튐
def grab(t, path):
    sh(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-ss', f'{max(0, t):.3f}', '-i', FINAL, '-frames:v', '1', path])
    return Image.open(path).convert('RGB') if os.path.exists(path) else Image.new('RGB', (W, H))

def pop_ratio(t):
    c, o, e = None, None, None
    r = subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-ss', f'{max(0, t - 0.03):.3f}', '-t', '0.06', '-i', base_audio, '-vn', '-ac', '1', '-ar', '48000', '-f', 's16le', '-'], capture_output=True)
    a = array.array('h'); a.frombytes(r.stdout[:len(r.stdout) // 2 * 2])
    if len(a) < 400: return 0.0, 0
    df = [abs(a[k + 1] - a[k]) for k in range(len(a) - 1)]
    mid = len(df) // 2
    near = max(df[mid - 24:mid + 24])
    rest = sorted(df[:mid - 100] + df[mid + 100:])
    base = rest[len(rest) // 2] + 1
    return near / base, near

bounds = []
for i in range(len(segs) - 1):
    a, b = segs[i], segs[i + 1]
    t = rel(b['target_timerange']['start'])
    pa, _ = mpath(a); pb, _ = mpath(b)
    contiguous = pa == pb and abs((a['source_timerange']['start'] + a['source_timerange']['duration']) - b['source_timerange']['start']) < 0.12 * US * (a.get('speed', 1) or 1)
    bounds.append(dict(i=i, t=t, contiguous=contiguous, fa=os.path.basename(pa)[-14:-4], fb=os.path.basename(pb)[-14:-4], sa=a.get('speed', 1.0), sb=b.get('speed', 1.0)))
tmp = tempfile.mkdtemp(prefix='pv_')
def job(bd):
    im0 = grab(bd['t'] - 0.12, os.path.join(tmp, f"a{bd['i']}.png")); im1 = grab(bd['t'] + 0.12, os.path.join(tmp, f"b{bd['i']}.png"))
    sm0 = im0.resize((64, 36)).convert('L'); sm1 = im1.resize((64, 36)).convert('L')
    bd['diff'] = round(sum(abs(x - y) for x, y in zip(sm0.tobytes(), sm1.tobytes())) / (64 * 36), 1)
    bd['pop'], bd['popabs'] = pop_ratio(bd['t'])
    bd['im'] = (im0, im1)
    return bd
with ThreadPoolExecutor(6) as ex:
    list(ex.map(job, bounds))
big = [b for b in bounds if not b['contiguous'] and b['diff'] > 60]
cuts = [b for b in bounds if not b['contiguous']]
pops = [b for b in bounds if b['pop'] > 10 and b['popabs'] > 4000 and not b['contiguous']]
row('INFO', '컷 경계', f'조각 사이 {len(bounds)}곳 중 이어진 조각 {len(bounds) - len(cuts)}곳, 실제 컷 {len(cuts)}곳. 화면이 크게 바뀌는 컷(밝기 차 60↑) {len(big)}곳 → 컷경계_*.jpg 눈으로 확인')
row('PASS' if not pops else 'WARN', '컷 순간 소리 튐', '컷 경계 ±1ms에서 갑자기 튀는 소리(딱 소리) ' + ('없음' if not pops else f'{len(pops)}곳 의심: ' + ', '.join(f'{fmt((b["t"]) * US + T0)}' for b in pops[:8]) + ' (말·박수 소리면 정상일 수 있음)'))
def lab(txt, wd, col=(0, 0, 0), bg=(235, 235, 235), h=22):
    im = Image.new('RGB', (wd, h), bg); dr = ImageDraw.Draw(im)
    dr.text((4, 2), txt, fill=col, font=ImageFont.truetype(KFONT, 14) if KFONT else None)
    return im
fw, fh = 320, round(320 * H / W)
per_sheet, cols = 12, 3
sheets = []
for sidx in range(0, max(len(bounds), 1), per_sheet):
    chunk = bounds[sidx:sidx + per_sheet]
    if not chunk: continue  # 조각이 하나뿐이라 컷 경계가 없는 영상(2026-11-16 통장작 쇼츠에서 빈 이미지 저장 오류)
    rows_n = (len(chunk) + cols - 1) // cols
    sheet = Image.new('RGB', (cols * (fw * 2 + 6), rows_n * (fh + 26)), (20, 20, 20))
    for k, bd in enumerate(chunk):
        x = (k % cols) * (fw * 2 + 6); y = (k // cols) * (fh + 26)
        flag = bd['diff'] > 60 and not bd['contiguous']
        txt = f"#{bd['i']}→{bd['i'] + 1} {fmt(bd['t'] * US + T0)} {'이어짐' if bd['contiguous'] else '컷'} 차이{bd['diff']}" + (' ★' if flag else '')
        sheet.paste(lab(txt, fw * 2, (255, 255, 255) if flag else (0, 0, 0), (170, 40, 40) if flag else (235, 235, 235)), (x, y))
        sheet.paste(bd['im'][0].resize((fw, fh)), (x, y + 22)); sheet.paste(bd['im'][1].resize((fw, fh)), (x + fw + 2, y + 22))
    pth = os.path.join(OUT, f'컷경계_{sidx // per_sheet + 1}.jpg')
    sheet.save(pth, quality=82); sheets.append(pth)

# 전체 격자(자막이 얹힌 모습)
nfr = 36
ts = [dur_prev * (k + 0.5) / nfr for k in range(nfr)]
with ThreadPoolExecutor(6) as ex:
    imgs = list(ex.map(lambda k: grab(ts[k], os.path.join(tmp, f'g{k}.png')), range(nfr)))
gcols = 6
gsheet = Image.new('RGB', (gcols * (fw + 4), ((nfr + gcols - 1) // gcols) * (fh + 22)), (20, 20, 20))
for k, im in enumerate(imgs):
    x = (k % gcols) * (fw + 4); y = (k // gcols) * (fh + 22)
    gsheet.paste(lab(fmt(ts[k] * US + T0), fw), (x, y)); gsheet.paste(im.resize((fw, fh)), (x, y + 22))
gpath = os.path.join(OUT, '전체_격자.jpg'); gsheet.save(gpath, quality=82)

# ───────────────────────── 5. 보고서
n_warn = sum(1 for r in R if r[0] == 'WARN')
md = [f'# 미리보기 검증 — {A.name}', '', f'결과: **{"확인 필요 " + str(n_warn) + "건" if n_warn else "수치상 문제 없음"}** (미리보기 {fmt(T1 - T0)}, {W}x{H})', '',
      '| 항목 | 상태 | 내용 |', '|---|---|---|'] + [f'| {it} | {st} | {tx} |' for st, it, tx in R] + [
      '', '## 눈으로 볼 파일', f'- 미리보기 영상: `{FINAL}`', f'- 전체 격자: `{gpath}`'] + [f'- 컷 경계: `{x}`' for x in sheets] + [
      '', '## 이 검증이 못 보는 것', '- 캡컷의 색보정·필터·전환·효과·키프레임·페이드·BGM 음량 곡선과 자막 글꼴 모양은 반영하지 않는다(구조·타이밍·소리 점검용 근사).',
      '- 배속 8배 이상 구간은 키프레임만 써서 거칠게 보인다.', '- 소리 수치는 사람이 듣는 것을 대신하지 못한다 — 말투·배경음의 거슬림은 직접 들어야 한다.']
open(os.path.join(OUT, '미리보기검증.md'), 'w', encoding='utf-8').write('\n'.join(md) + '\n')
json.dump(dict(rows=R, preview=FINAL, grid=gpath, cut_sheets=sheets, lufs=LUFS, tp=TP,
               bounds=[{k: v for k, v in b.items() if k != 'im'} for b in bounds]), open(os.path.join(OUT, '미리보기검증.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
shutil.rmtree(tmp, ignore_errors=True)
print('\n'.join(f'[{st}] {it}: {tx}' for st, it, tx in R))
print('보고서:', os.path.join(OUT, '미리보기검증.md'))
