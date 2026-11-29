#!/usr/bin/env python3
"""Fish Audio 나레이션 생성: 문장별 mp3 + 길이 목록.
사용법: python3 narrate.py lines.json [출력폴더]
  lines.json: [{"id":"01","text":"읽는 문장(십이 볼트)","sub":"자막 문장(12V)"}, ...]
  text는 음성용(숫자·약자를 읽는 대로), sub는 해설 자막용(숫자·영문). 숫자가 있으면 sub를 반드시 따로 쓴다(2026-11-09 프로젝터 리뷰).
  영상에서 한 말·공식 사양으로 확인한 사실만 쓴다. 영상에서 말하지 않은 혜택(보증·사은품)은 넣지 않는다(사용자가 지움).
고정 설정(사용자 확정): 모델 "따뜻하고 차분한 일상 보이스", s1, temperature 0.9, top_p 0.9, normalize, 0.9배속(ffmpeg atempo). 사투리 철자는 쓰지 않는다.
API 키: ~/.config/fish-audio/key 또는 환경변수 FISH_AUDIO_API_KEY (채팅에 붙이지 말 것). 사용자가 연결해 둔 기본 나레이션 엔진 — 글자 수는 보고서에 적는다.
"""
import json, os, subprocess, sys, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sub_segment import spelled_numbers
REF = os.environ.get('FISH_AUDIO_VOICE_ID', '')  # Fish Audio 내 목소리 모델 ID(사용자가 직접 설정)
SPEED = 0.9
lines = json.load(open(sys.argv[1], encoding='utf-8'))
out = os.path.abspath(sys.argv[2] if len(sys.argv) > 2 else 'narration')
os.makedirs(out, exist_ok=True)
_kf = os.path.expanduser('~/.config/fish-audio/key')  # 윈도우: C:\Users\<이름>\.config\fish-audio\key
key = (os.environ.get('FISH_AUDIO_API_KEY') or os.environ.get('FISH_API_KEY') or (open(_kf).read() if os.path.exists(_kf) else '')).strip()
if not key:
    sys.exit('Fish Audio 키가 없음: ~/.config/fish-audio/key 파일 또는 환경변수 FISH_AUDIO_API_KEY (사용자가 직접 저장, 채팅에 붙이지 않음)')
_bad = [(l['id'], spelled_numbers(l.get('sub', l['text']))) for l in lines if spelled_numbers(l.get('sub', l['text']))]
if _bad: sys.exit('해설 자막에 읽는 표기가 들어감 — 이 줄에 "sub"(숫자·영문 표기)를 따로 적는다: ' + '; '.join(f'{i} {x}' for i, x in _bad))
print('글자 수 합계:', sum(len(l['text']) for l in lines))
res = []
for l in lines:
    req = urllib.request.Request('https://api.fish.audio/v1/tts', method='POST', headers={
        'Authorization': f'Bearer {key}', 'Content-Type': 'application/json', 'model': 's1'},
        data=json.dumps({'text': l['text'], 'reference_id': REF, 'format': 'wav', 'temperature': 0.9, 'top_p': 0.9, 'normalize': True}).encode())
    raw = os.path.join(out, f"_{l['id']}.wav")
    with urllib.request.urlopen(req, timeout=180) as r, open(raw, 'wb') as f:
        f.write(r.read())
    mp3 = os.path.join(out, f"{l['id']}.mp3")
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', raw, '-af', f'atempo={SPEED}', '-c:a', 'libmp3lame', '-b:a', '192k', mp3], check=True)
    os.remove(raw)
    dur = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', mp3], capture_output=True, text=True).stdout)
    res.append({'id': l['id'], 'text': l['text'], 'sub': l.get('sub', l['text']), 'file': mp3, 'sec': round(dur, 2)})
    print(l['id'], round(dur, 1), '초')
json.dump(res, open(os.path.join(out, 'durations.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
