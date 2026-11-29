#!/usr/bin/env python3
"""촬영 원본 회전 점검(휴대폰 영상은 회전 정보가 틀리게 기록되는 일이 있다 — 가로로 찍었는데 -90°로 기록 등).

  scan  : 영상 폴더의 파일 중 회전 정보(display matrix)가 있는 것을 찾아, "기록대로"와 "기록 무시" 화면을 나란히 놓은
          비교 이미지를 <work>/회전점검/<이름>.jpg로 만들고, <work>/rotation.json에 판단 칸("decision": "?")을 만든다.
          → 비교 이미지를 직접 열어 글자·받침·사람 방향으로 판단해 decision을 "ok"(기록대로 맞음) 또는 "fixed"(기록이 틀림)로 적는다.
  fix   : decision이 "fixed"인 파일마다 회전 정보만 0으로 바꾼 무손실 사본(-c copy, 다시 인코딩 없음)을 <work>/회전보정/에 만들고
          "use"에 경로를 적는다. 원본은 바꾸지 않는다.
make_multi_project.py가 rotation.json을 읽어 "fixed" 파일을 사본으로 바꿔 넣고, release_check.py가 판단 누락을 불합격으로 잡는다.
사용법: python -X utf8 rotation_check.py scan <영상 폴더> [--work <output>]
        python -X utf8 rotation_check.py fix [--work <output>]
"""
import glob, json, os, subprocess, sys, unicodedata
cmd = sys.argv[1]
WORK = sys.argv[sys.argv.index('--work') + 1] if '--work' in sys.argv else os.getcwd()
RJ = os.path.join(WORK, 'rotation.json')
nk = lambda s: unicodedata.normalize('NFC', os.path.abspath(s).replace('\\', '/'))
rot = json.load(open(RJ, encoding='utf-8')) if os.path.exists(RJ) else {
    '_설명': 'rotation_check.py scan이 만든 판단 칸. decision: ok(기록대로 맞음) | fixed(기록이 틀려 회전 정보만 바로잡은 사본 사용) | ?(아직 안 봄). 근거도 한 줄 적는다.'}


def angle(f):
    r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream_side_data=rotation', '-of', 'csv=p=0', f],
                       capture_output=True, text=True).stdout.strip().split(',')[0]
    try: return int(float(r))
    except ValueError: return 0


def frame(f, out, raw):
    d = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', f], capture_output=True, text=True).stdout or 10)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', *(['-noautorotate'] if raw else []), '-ss', str(min(5, d / 3)), '-i', f, '-frames:v', '1',
                    '-vf', 'scale=480:480:force_original_aspect_ratio=decrease,pad=480:480:(ow-iw)/2:(oh-ih)/2,format=yuvj420p', out], check=True)


if cmd == 'scan':
    src = sys.argv[2]; outd = os.path.join(WORK, '회전점검'); os.makedirs(outd, exist_ok=True)
    files = sorted({nk(f): f for e in ('mp4', 'MP4', 'mov', 'MOV') for f in glob.glob(os.path.join(src, f'*.{e}'))
                    if not os.path.basename(f).startswith('._')}.values())  # 윈도우는 대소문자 구분이 없어 같은 파일이 두 번 잡힌다
    n = 0
    for f in files:
        a = angle(f)
        if a == 0: continue
        k = nk(f); n += 1
        base = os.path.splitext(os.path.basename(f))[0]
        A, B = os.path.join(outd, base + '_a.jpg'), os.path.join(outd, base + '_b.jpg')
        frame(f, A, False); frame(f, B, True)
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', A, '-i', B, '-filter_complex', 'hstack,format=yuvj420p', os.path.join(outd, base + '.jpg')], check=True)
        os.remove(A); os.remove(B)
        rot.setdefault(k, {'meta': a, 'decision': '?'})
        print(f'{os.path.basename(f)}: 회전 {a}° → {outd}/{base}.jpg (왼쪽 기록대로 / 오른쪽 기록 무시) 판단: {rot[k]["decision"]}')
    print(f'회전 정보 있는 파일 {n}개 / 전체 {len(files)}개. 비교 이미지를 보고 {RJ}의 decision을 ok/fixed로 적은 뒤 "fix"를 실행한다.')
elif cmd == 'fix':
    outd = os.path.join(WORK, '회전보정'); os.makedirs(outd, exist_ok=True)
    for k, v in rot.items():
        if k.startswith('_') or v.get('decision') != 'fixed': continue
        dst = nk(os.path.join(outd, os.path.basename(k)))
        if not os.path.exists(dst):
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-display_rotation:v:0', '0', '-i', k, '-map', '0', '-c', 'copy', '-map_metadata', '0', dst], check=True)
        assert angle(dst) == 0, dst
        v['use'] = dst; print('사본:', dst)
    undecided = [os.path.basename(k) for k, v in rot.items() if not k.startswith('_') and v.get('decision') not in ('ok', 'fixed')]
    if undecided: print('아직 판단 안 한 파일:', ', '.join(undecided))
else:
    sys.exit('명령: scan | fix')
json.dump(rot, open(RJ, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
