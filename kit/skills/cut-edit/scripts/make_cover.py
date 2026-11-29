#!/usr/bin/env python3
"""캡컷 프로젝트 목록 표지(draft_cover.jpg)를 "영상 한 장면 + 제목"으로 만든다.
틀 프로젝트를 복사해 만들면 표지가 모두 같아 목록에서 구분이 안 된다(2026-11-06 사용자 요청) → make_multi_project가 만든 뒤 자동으로 부른다.
- 배경: 메인 영상에서 편집본 35% 지점 촬영 장면(그래픽·엔딩 클립 제외)
- 글자: 제목(크게), 꼬리표(완성편집/컷편집 등, 이름 끝에서 자동), 길이·마지막으로 고친 날. Remotion "Cover"(~/remotion-cards/src/Cover.jsx)
사용법: python -X utf8 make_cover.py <프로젝트> [--title "구독자 인터뷰 Q&A"] [--tag 완성편집] [--out 미리보기.jpg]
  --out 을 주면 프로젝트는 건드리지 않고 그 파일로만 만든다(캡컷이 켜져 있어도 됨). 없으면 프로젝트 표지를 바꾼다(캡컷 종료 필요, 이전 표지는 draft_cover_이전.jpg).
"""
import datetime, json, os, shutil, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from capcut_lib import Project, require_closed

a = sys.argv; NAME = a[1]
opt = lambda k: a[a.index(k) + 1] if k in a else None
OUT = opt('--out')
TAGS = ('완성편집', '컷편집', '1차편집', '리뷰')


def guess(name):
    """프로젝트 이름 → (제목, 꼬리표). 예: 구독자인터뷰_QnA_완성편집 → ("구독자인터뷰 QnA", "완성편집")"""
    parts = name.split('_'); tag = ''
    while parts and any(parts[-1].startswith(t) for t in TAGS[:3]) or (parts and parts[-1].lower() in ('v2', 'v3')):
        tag = (parts.pop() + ' ' + tag).strip()
    return ' '.join(parts) or name, tag


title, tag = guess(NAME)
title = opt('--title') or title; tag = opt('--tag') if '--tag' in a else tag
p = Project(NAME); bi = p.by_id()
segs = sorted(p.main_video()['segments'], key=lambda s: s['target_timerange']['start'])
real = [s for s in segs if not any(k in bi[s['material_id']][1]['path'].replace('\\', '/') for k in ('/remotion/', '/onlineMaterial/'))]
total = p.d['duration']
s = min(real or segs, key=lambda s: abs(s['target_timerange']['start'] + s['target_timerange']['duration'] / 2 - total * 0.35))
src = bi[s['material_id']][1]['path']
t = (s['source_timerange']['start'] + s['source_timerange']['duration'] / 2) / 1e6
RC = os.environ.get('CUTEDIT_REMOTION') or os.path.expanduser('~/remotion-cards')
bg = f'cover_bg_{abs(hash(NAME)) % 100000}.jpg'
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{t:.2f}', '-i', src, '-frames:v', '1',
                '-vf', 'scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080', '-q:v', '3', f'{RC}/public/{bg}'], check=True)
m, sec = divmod(int(total / 1e6), 60)
sub = f'{m}:{sec:02d} · {datetime.date.fromtimestamp(os.path.getmtime(os.path.join(p.dir, "draft_content.json"))):%Y-%m-%d}'  # 프로젝트를 마지막으로 고친 날
props = json.dumps({'title': title, 'tag': tag, 'sub': sub, 'bgName': bg}, ensure_ascii=False)
png = os.path.join(tempfile.mkdtemp(prefix='cover_'), 'cover.png')
subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'render.py'), 'still', 'Cover', png, '--props', props, '--frame', '0'],
               check=True, stdout=subprocess.DEVNULL)
os.remove(f'{RC}/public/{bg}')
if OUT:
    dst = OUT
else:
    require_closed()
    dst = os.path.join(p.dir, 'draft_cover.jpg')
    if os.path.exists(dst) and not os.path.exists(os.path.join(p.dir, 'draft_cover_이전.jpg')):
        shutil.copy(dst, os.path.join(p.dir, 'draft_cover_이전.jpg'))
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', png, '-q:v', '2', dst], check=True)
if not OUT:  # 캡컷은 타임라인 폴더(Timelines/<id>/draft_cover.jpg)에도 표지를 둔다 — 둘 다 바꾼다
    tdir = os.path.join(p.dir, 'Timelines')
    for x in os.listdir(tdir):
        if os.path.exists(os.path.join(tdir, x, 'draft_cover.jpg')): shutil.copy(dst, os.path.join(tdir, x, 'draft_cover.jpg'))
shutil.rmtree(os.path.dirname(png), True)
print(f'표지: {NAME} → "{title}" [{tag}] {sub} → {dst}')
