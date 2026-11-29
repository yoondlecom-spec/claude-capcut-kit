#!/usr/bin/env python3
"""로고 준비: 배경 지우기·원형 자르기·색 뽑기 (Pillow 필요: 강의 키트 설치에 포함).

  python prep_logo.py 원본.png 출력.png            가장자리에서 이어진 배경색을 투명하게(바깥만, 로고 안의 같은 색은 남김)
  python prep_logo.py 원본.png 출력.png --circle   가운데 원 바깥을 투명하게(원형 엠블럼)
  python prep_logo.py 원본.png 출력.png --tol 40   배경색 허용 차이(기본 32)
  python prep_logo.py 로고.png --colors            주요 색 6개(밝기 포함) → brand.json colors 고를 때
원본은 바꾸지 않는다.
"""
import sys
from collections import deque
from PIL import Image, ImageDraw

a = sys.argv[1:]
if not a:
    sys.exit(__doc__)
src = a[0]
im = Image.open(src).convert('RGBA')

if '--colors' in a:
    small = im.copy(); small.thumbnail((200, 200))
    data = small.get_flattened_data() if hasattr(small, 'get_flattened_data') else small.getdata()
    px = [p[:3] for p in data if p[3] > 200]
    if not px:
        sys.exit('불투명한 픽셀이 없습니다')
    q = Image.new('RGB', (len(px), 1)); q.putdata(px)
    pal = q.quantize(colors=6, method=Image.Quantize.MEDIANCUT)
    counts = sorted(pal.getcolors(), reverse=True); P = pal.getpalette()
    for n, i in counts:
        r, g, b = P[i * 3:i * 3 + 3]
        lum = (r * 299 + g * 587 + b * 114) / 1000
        print(f'#{r:02X}{g:02X}{b:02X}  비율 {n / len(px):5.1%}  밝기 {lum:5.1f} ({"어두움" if lum < 110 else "밝음" if lum > 180 else "중간"})')
    sys.exit(0)

out = a[1]
tol = int(a[a.index('--tol') + 1]) if '--tol' in a else 32
w, h = im.size
if '--circle' in a:
    r = min(w, h) // 2 - 2
    mask = Image.new('L', (w, h), 0)
    ImageDraw.Draw(mask).ellipse((w // 2 - r, h // 2 - r, w // 2 + r, h // 2 + r), fill=255)
    im.putalpha(Image.composite(im.getchannel('A'), Image.new('L', (w, h), 0), mask))
    im = im.crop((w // 2 - r, h // 2 - r, w // 2 + r, h // 2 + r))
else:
    px = im.load()
    corners = [px[0, 0], px[w - 1, 0], px[0, h - 1], px[w - 1, h - 1]]
    bg = tuple(sorted(c[k] for c in corners)[1] for k in range(3))  # 네 귀퉁이의 대표색
    near = lambda c: c[3] > 0 and sum(abs(c[k] - bg[k]) for k in range(3)) <= tol * 3
    seen = bytearray(w * h); dq = deque()
    for x in range(w):
        dq.append((x, 0)); dq.append((x, h - 1))
    for y in range(h):
        dq.append((0, y)); dq.append((w - 1, y))
    while dq:
        x, y = dq.popleft()
        if not (0 <= x < w and 0 <= y < h) or seen[y * w + x]:
            continue
        seen[y * w + x] = 1
        c = px[x, y]
        if not near(c):
            continue
        px[x, y] = (c[0], c[1], c[2], 0)
        dq.extend(((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)))
    bbox = im.getchannel('A').getbbox()
    if bbox:
        im = im.crop(bbox)
side = max(im.size)
sq = Image.new('RGBA', (side, side), (0, 0, 0, 0)); sq.paste(im, ((side - im.width) // 2, (side - im.height) // 2))
sq.save(out)
print('저장:', out, sq.size)
