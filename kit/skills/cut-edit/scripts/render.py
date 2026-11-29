#!/usr/bin/env python3
"""Remotion 컴포지션을 영상 파일로 렌더링한다 (macOS 13 등에서 Remotion 내장 인코더가 안 돌 수 있어 어디서나 프레임 → 시스템 ffmpeg 방식 사용).

  overlay  : 투명 배경 ProRes 4444 .mov  (정보 카드. 캡컷이 그대로 겹쳐 보여 줌)
  full     : 불투명 H.264 .mp4 + 효과음   (챕터 영상처럼 클립 사이에 끼우는 장면)
  still    : 정지 화면 PNG (디자인 확인용)
Remotion 프로젝트는 ~/remotion-cards (없으면 강의 키트 설치 스크립트 install/setup.py가 만든다).
사용법:
  python3 render.py overlay <Composition> <출력.mov>
  python3 render.py full <Composition> <출력.mp4> --props '{"num":"02","title":"…","bgName":"bg_ch02.jpg"}' --sfx <효과음.wav> --seconds 2.5
  python3 render.py still <Composition> <출력.png> --frame 45
  (모든 모드 공통) --theme <테마.json 경로 또는 themes/ 안의 이름>   영상 분위기(색·글꼴·움직임). 없으면 채널 기본 디자인
"""
import atexit, json, os, platform, shutil, subprocess, sys, tempfile

RC = os.environ.get('CUTEDIT_REMOTION') or os.path.expanduser('~/remotion-cards')
WIN = platform.system() == 'Windows'
NODE = os.path.expanduser('~/.local/node' if WIN else '~/.local/node/bin')
ENV = dict(os.environ, PATH=NODE + os.pathsep + os.environ['PATH'])
NPX = 'npx.cmd' if WIN else 'npx'
mode, comp, out = sys.argv[1:4]
opt = dict(zip(sys.argv[4::2], sys.argv[5::2]))
if '--theme' in opt:
    # 영상 분위기(테마): JSON 파일 경로, 또는 ~/remotion-cards/themes/<이름>.json 의 이름. 값 설명은 src/theme.jsx 맨 위.
    tp = opt['--theme']
    if not os.path.exists(tp):
        tp = os.path.join(RC, 'themes', tp if tp.endswith('.json') else tp + '.json')
    if not os.path.exists(tp):
        sys.exit(f'테마 파일이 없다: {opt["--theme"]} (찾은 곳: {tp})')
    ENV['REMOTION_THEME'] = json.dumps(json.load(open(tp, encoding='utf-8')), ensure_ascii=False)
props = []
if '--props' in opt:
    fd, pf = tempfile.mkstemp(suffix='.json')
    with os.fdopen(fd, 'w', encoding='utf-8') as fh:
        fh.write(opt['--props'])
    atexit.register(lambda: os.path.exists(pf) and os.remove(pf))
    props = [f'--props={pf}']


def remotion(*a):
    r = subprocess.run([NPX, 'remotion', *a, '--timeout=120000', *props], cwd=RC, env=ENV, capture_output=True, text=True, shell=WIN)
    if r.returncode:
        sys.exit('Remotion 실패:\n' + '\n'.join(l for l in (r.stdout + r.stderr).splitlines() if not l.strip().startswith('at '))[-1500:])


if mode == 'still':
    remotion('still', 'src/index.jsx', comp, os.path.abspath(out), f"--frame={opt.get('--frame', 45)}"); print(out); sys.exit(0)

frames = tempfile.mkdtemp(prefix='frames_')
atexit.register(shutil.rmtree, frames, True)  # 실패해도 프레임 폴더를 남기지 않는다
fmt_img = 'png' if mode == 'overlay' else 'jpeg'
remotion('render', 'src/index.jsx', comp, frames, '--sequence', f'--image-format={fmt_img}', *(['--jpeg-quality=95'] if fmt_img == 'jpeg' else []))
# 윈도우 ffmpeg는 -pattern_type glob을 지원하지 않는다 → 번호 패턴(element-%0Nd)으로 읽는다
imgs = [f for f in os.listdir(frames) if f.startswith('element-') and f.endswith('.' + fmt_img)]
if not imgs:
    sys.exit('Remotion이 프레임을 만들지 않았습니다: ' + frames)
nums = [os.path.splitext(f)[0].rsplit('-', 1)[1] for f in imgs]
pad = len(nums[0]) if len({len(n) for n in nums}) == 1 else 0
pattern = os.path.join(frames, f'element-%0{pad}d.{fmt_img}' if pad else f'element-%d.{fmt_img}')
ff = ['ffmpeg', '-nostdin', '-hide_banner', '-loglevel', 'error', '-y', '-framerate', '30',
      '-start_number', str(min(int(n) for n in nums)), '-i', pattern]
if mode == 'overlay':
    ff += ['-c:v', 'prores_ks', '-profile:v', '4444', '-pix_fmt', 'yuva444p10le', '-alpha_bits', '16', '-vendor', 'apl0', out]
else:
    sec = opt.get('--seconds', '2.5')
    if '--sfx' in opt:
        ff += ['-i', opt['--sfx'], '-filter_complex', f'[1:a]apad,atrim=0:{sec},aformat=channel_layouts=stereo,aresample=48000[a]',
               '-map', '0:v', '-map', '[a]', '-c:a', 'aac', '-b:a', '192k']
    ff += ['-c:v', 'libx264', '-crf', '16', '-pix_fmt', 'yuv420p', '-r', '30', '-t', sec, '-movflags', '+faststart', out]
subprocess.run(ff, check=True)
print('완료:', out)
