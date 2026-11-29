#!/usr/bin/env python3
"""Remotion 정보 카드 레이아웃 검사(근사): 렌더한 카드 한 장(PNG, 또는 투명 .mov/.mp4의 한 프레임)을 보고
 ① 화면 가장자리에 붙었거나 잘린 곳  ② 글자·바탕 대비가 낮은 곳  ③ 너무 작은 글자 줄
을 찾아 표로 알려 준다. 읽기 전용(파일을 바꾸지 않는다).

사용법: python -X utf8 card_qc.py <카드.png|카드.mov> [--at 초] [--margin 0.035] [--min-text 0.02] [--json]
  --at        영상이면 이 시각의 프레임을 쓴다(기본: 길이의 60% — 카드가 다 들어온 뒤).
  --margin    가장자리 안전 여백(짧은 변 대비 비율, 기본 3.5%). 이 안쪽에 불투명 픽셀이 있으면 경고.
  --min-text  글자 줄 높이 하한(짧은 변 대비 비율, 기본 2%). 이보다 낮은 줄은 작은 글자 의심.
종료 코드: 경고가 있으면 1, 없으면 0.

한계(꼭 알 것): 픽셀만 보는 근사다. 글꼴 크기를 직접 읽지 않고 "글자처럼 보이는 줄의 높이"로 어림하므로
막대 그래프·아이콘이 섞이면 틀릴 수 있다. 경고는 정지 화면을 눈으로 보는 일을 대신하지 않고 어디를 볼지 알려 줄 뿐이다.
기준 출처: 대비 4.5(WCAG AA, 큰 글자 3.0), 짧은 변의 2.6% 미만 글자 경고(digitalsamba/claude-code-video-toolkit qc.py --layout).
"""
import argparse, json, os, subprocess, sys, tempfile
from PIL import Image

ap = argparse.ArgumentParser()
ap.add_argument('path')
ap.add_argument('--at', type=float, default=None)
ap.add_argument('--margin', type=float, default=0.035)
ap.add_argument('--min-text', dest='min_text', type=float, default=0.02)
ap.add_argument('--json', action='store_true')
A = ap.parse_args()


def load(path):
    if path.lower().endswith(('.png', '.jpg', '.jpeg', '.webp')):
        return Image.open(path).convert('RGBA')
    pr = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', path], capture_output=True, text=True)
    dur = float(pr.stdout.strip() or 0)
    t = A.at if A.at is not None else dur * 0.6
    tmp = os.path.join(tempfile.mkdtemp(prefix='cardqc_'), 'f.png')
    r = subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-ss', f'{t:.3f}', '-i', path, '-frames:v', '1', '-pix_fmt', 'rgba', tmp], capture_output=True, text=True)
    if not os.path.exists(tmp):
        sys.exit('프레임을 뽑지 못했다: ' + r.stderr[-300:])
    return Image.open(tmp).convert('RGBA')


def lum(r, g, b):
    def f(c):
        c /= 255.0
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def ratio(l1, l2):
    a, b = max(l1, l2), min(l1, l2)
    return (a + 0.05) / (b + 0.05)


im = load(A.path)
W, H = im.size
short = min(W, H)
px = im.load()
# 불투명 픽셀 마스크(알파가 의미 없는 불투명 PNG면 전체가 불투명 → 가장자리 검사는 건너뛴다)
alpha = im.getchannel('A')
hist = alpha.histogram()
opaque_total = sum(hist[129:])
has_alpha = hist[0] + sum(hist[1:128]) > 0.02 * W * H   # 투명 영역이 2% 넘게 있어야 투명 카드로 본다
rows = []   # (상태, 항목, 내용)

# bbox
bb = alpha.point(lambda v: 255 if v > 128 else 0).getbbox()
if not bb:
    rows.append(('WARN', '내용', '불투명한 픽셀이 없다(빈 화면)'))
else:
    x0, y0, x1, y1 = bb
    # ① 가장자리
    if has_alpha:
        m = round(short * A.margin)
        hit = []
        if x0 < m: hit.append(f'왼쪽 {x0}px')
        if y0 < m: hit.append(f'위 {y0}px')
        if W - x1 < m: hit.append(f'오른쪽 {W - x1}px')
        if H - y1 < m: hit.append(f'아래 {H - y1}px')
        cut = [n for n, v in (('왼쪽', x0), ('위', y0), ('오른쪽', W - x1), ('아래', H - y1)) if v <= 0]
        if cut:
            rows.append(('WARN', '가장자리 잘림', f'카드가 화면 {"·".join(cut)} 끝까지 닿아 잘렸을 수 있다(카드 영역 {x0},{y0}~{x1},{y1} / 화면 {W}x{H})'))
        elif hit:
            rows.append(('WARN', '안전 여백', f'가장자리 여백 {m}px({A.margin * 100:.1f}%) 안쪽: ' + ', '.join(hit) + ' — 시청 기기에서 잘릴 수 있다'))
        else:
            rows.append(('PASS', '가장자리', f'카드 영역 {x0},{y0}~{x1},{y1} — 안전 여백({m}px) 안에 들어옴'))
    else:
        rows.append(('INFO', '가장자리', '투명한 영역이 거의 없는 이미지라 카드 영역을 가려내지 못해 건너뜀(투명 카드 .mov/.png로 검사)'))

    # 카드 안쪽만 잘라 분석(투명 카드는 bbox, 아니면 전체)
    sub = im.crop(bb) if has_alpha else im
    sw, sh_ = sub.size
    sp = sub.load()
    step = max(1, round(max(sw, sh_) / 900))   # 큰 이미지는 솎아서 계산
    samples = []
    for y in range(0, sh_, step):
        for x in range(0, sw, step):
            r, g, b, a = sp[x, y]
            if a > 200:
                samples.append((r, g, b))
    if samples:
        # 바탕(패널) 색 = 가장 흔한 색(32단계로 묶어 센다). 글자 후보 = 바탕과 색 거리가 큰 픽셀
        cnt_q = {}
        for r, g, b in samples:
            k = (r >> 3, g >> 3, b >> 3); cnt_q[k] = cnt_q.get(k, 0) + 1
        qk = max(cnt_q, key=cnt_q.get)
        pr_, pg_, pb_ = [(v << 3) + 4 for v in qk]
        panel = lum(pr_, pg_, pb_)
        DIST = 18   # 바탕과 이 이상 다른 색이면 글자·그림 후보(채널 최대 차이)
        far = lambda r, g, b: max(abs(r - pr_), abs(g - pg_), abs(b - pb_)) > DIST
        # 글자 줄 찾기: 바탕과 다른 픽셀이 있는 가로 줄이 이어진 묶음
        band_rows = []
        for y in range(0, sh_, 1):
            cnt = 0
            for x in range(0, sw, max(1, step)):
                r, g, b, a = sp[x, y]
                if a > 200 and far(r, g, b):
                    cnt += 1
            band_rows.append(cnt >= max(2, sw // 200))
        bands, start = [], None
        for y, on in enumerate(band_rows + [False]):
            if on and start is None: start = y
            if not on and start is not None:
                bands.append((start, y - start)); start = None
        bands = [(y, h) for y, h in bands if h >= 4]   # 4px 미만은 선·잡티
        lim = A.min_text * short
        # 줄 높이가 아주 큰 것(막대·그림)은 글자 줄이 아니므로 제외하고, 글자 크기로 볼 만한 줄만 평가
        textish = [(y, h) for y, h in bands if h <= short * 0.12]

        # ② 대비(줄마다): 줄 안의 글자 후보 중 바탕과 가장 뚜렷하게 다른 상위 30%의 중앙값 — 가장자리 안티앨리어싱을 덜어 낸다.
        #    줄마다 따로 재야 선명한 제목이 흐린 본문을 가리지 않는다.
        def line_ratio(y0_, h_):
            rs = []
            for yy in range(y0_, min(sh_, y0_ + h_), max(1, step)):
                for xx in range(0, sw, max(1, step)):
                    r, g, b, a = sp[xx, yy]
                    if a > 200 and far(r, g, b):
                        rs.append(ratio(lum(r, g, b), panel))
            if len(rs) < 8:
                return None
            rs.sort(); core = rs[int(len(rs) * 0.7):]
            return core[len(core) // 2]
        lr = [(y, h, line_ratio(y, h)) for y, h in textish]
        lr = [(y, h, v) for y, h, v in lr if v is not None]
        bad = [(y, h, v) for y, h, v in lr if v < 3.0]
        mid = [(y, h, v) for y, h, v in lr if 3.0 <= v < 4.5]
        if lr:
            worst = min(v for _, _, v in lr)
            if bad:
                rows.append(('WARN', '글자 대비', f'글자 줄 {len(lr)}개 중 바탕 대비 3.0:1 미만 {len(bad)}개(가장 낮음 {worst:.1f}:1) — 카드 안 y=' +
                             ', '.join(f'{y}({v:.1f}:1)' for y, _, v in bad[:6]) + ' 부근이 흐릿할 수 있다. 기준 4.5:1(큰 글자 3.0:1)'))
            elif mid:
                rows.append(('INFO', '글자 대비', f'가장 낮은 줄 {worst:.1f}:1 — 큰 글자 기준(3.0)은 넘고 일반 글자 기준(4.5) 미만인 줄 {len(mid)}개. 작은 글자면 확인'))
            else:
                rows.append(('PASS', '글자 대비', f'글자 줄 {len(lr)}개 모두 4.5:1 이상(가장 낮음 {worst:.1f}:1)'))
        else:
            rows.append(('INFO', '글자 대비', '글자 줄을 가려내지 못해 판단 생략'))

        # ③ 작은 글자
        small = [(y, h) for y, h in textish if h < lim]
        if textish:
            hs = sorted(h for _, h in textish)
            rows.append(('PASS' if not small else 'WARN', '작은 글자',
                         f'글자 줄 {len(textish)}개 중 높이 {lim:.0f}px({A.min_text * 100:.1f}%) 미만 {len(small)}개 (가장 작은 줄 {hs[0]}px)' +
                         ('' if not small else ' — 카드 안 y=' + ', '.join(str(y) for y, _ in small[:6]) + ' 부근, 휴대폰에서 읽기 어려울 수 있다')))
        else:
            rows.append(('INFO', '작은 글자', '글자 줄을 가려내지 못해 판단 생략'))

n_warn = sum(1 for r in rows if r[0] == 'WARN')
if A.json:
    print(json.dumps(dict(file=A.path, size=[W, H], rows=rows, warn=n_warn), ensure_ascii=False, indent=1))
else:
    print(f'카드 검사: {os.path.basename(A.path)} ({W}x{H})')
    for st, it, tx in rows:
        print(f'[{st}] {it}: {tx}')
    print('→ ' + (f'확인 필요 {n_warn}건(정지 화면을 눈으로 확인)' if n_warn else '수치상 문제 없음(눈으로 한 번은 본다)'))
sys.exit(1 if n_warn else 0)
