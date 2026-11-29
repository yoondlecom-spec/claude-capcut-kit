#!/usr/bin/env python3
"""1단계 오디오 분석: 음량 곡선(10ms dB) + 영상↔MP3(자막 기준) 시차 + 평균 음량.

- 자막(SRT)·MP3는 보통 캡컷에서 앞부분을 잘라낸 타임라인이라 원본 영상과 시차가 있다.
  두 오디오를 상호상관해서 시차를 재고, 처음·중간·끝에서 같은지(드리프트 없음) 확인한다.
- 결과: cutedit.json의 offset, work_dir/envelope.pkl
사용법: python3 analyze_audio.py [cutedit.json]
"""
import array, json, math, os, pickle, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(__file__))
from capcut_lib import load_config

cfg = load_config(sys.argv[1] if len(sys.argv) > 1 else None)
tmp = tempfile.mkdtemp()


def pcm(src, out, stream='0:a:0'):
    subprocess.run(['ffmpeg', '-nostdin', '-hide_banner', '-loglevel', 'error', '-y', '-i', src, '-map', stream,
                    '-ac', '1', '-ar', '8000', '-f', 's16le', out], check=True)
    a = array.array('h'); a.frombytes(open(out, 'rb').read()); return a


def env(a, hz, log=True):
    n = 8000 // hz; out = []
    for i in range(0, len(a) - n, n):
        s = sum(x * x for x in a[i:i + n:2]) / (n / 2)
        r = math.sqrt(s)
        out.append(math.log1p(r) if log else (20 * math.log10(r / 32768) if r > 0 else -100))
    return out


ref = cfg.get('mp3') or cfg['video']
print('오디오 추출 중…')
v = pcm(cfg['video'], os.path.join(tmp, 'v.raw'))
m = pcm(ref, os.path.join(tmp, 'm.raw')) if cfg.get('mp3') else v

# 무음 판단용 음량 곡선 (MP3 = 자막 타임라인 기준)
db = env(m, 100, log=False)
pickle.dump(db, open(os.path.join(cfg['work_dir'], 'envelope.pkl'), 'wb'))
srt_sorted = sorted(db)
print('음량 분포(dBFS): 하위10%', round(srt_sorted[len(db) // 10], 1), '/ 중앙', round(srt_sorted[len(db) // 2], 1))


def best_lag(ve, me, hz, t, lo, hi, win):
    i0 = int(t * hz); w = me[i0:i0 + win * hz]; L = len(w)
    mu = sum(w) / L; w = [x - mu for x in w]; nw = math.sqrt(sum(x * x for x in w)) or 1
    best = (-2, 0)
    for lag in range(int(lo * hz), int(hi * hz) + 1):
        j = i0 + lag
        if j < 0 or j + L > len(ve):
            continue
        seg = ve[j:j + L]; ms = sum(seg) / L
        num = sum(a * (b - ms) for a, b in zip(w, seg)); den = math.sqrt(sum((b - ms) ** 2 for b in seg)) or 1
        c = num / (nw * den)
        if c > best[0]:
            best = (c, lag / hz)
    return best


if cfg.get('mp3'):
    dur = len(m) / 8000
    ve, me = env(v, 50), env(m, 50)
    coarse = [best_lag(ve, me, 50, t, -5, 120, 30) for t in (min(60, dur * 0.1), dur * 0.5, dur * 0.85)]
    print('대략 시차:', [(round(c, 3), l) for c, l in coarse])
    lag0 = coarse[1][1]
    vf, mf = env(v, 400), env(m, 400)
    fine = [best_lag(vf, mf, 400, t, lag0 - 0.2, lag0 + 0.2, 10) for t in (min(60, dur * 0.1), dur * 0.5, dur * 0.85)]
    lags = [l for _, l in fine]
    print('정밀 시차:', [(round(c, 3), l) for c, l in fine])
    if max(lags) - min(lags) > 0.05:
        print('⚠ 처음·중간·끝 시차가 다릅니다(드리프트). 구간별로 맞춰야 합니다.')
    cfg_raw = json.load(open(cfg['_path'], encoding='utf-8'))
    cfg_raw['offset'] = round(sum(lags) / len(lags), 4)
    json.dump(cfg_raw, open(cfg['_path'], 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
    print(f"시차 {cfg_raw['offset']}초 저장 (영상 시각 = MP3 시각 + 시차)")

r = subprocess.run(['ffmpeg', '-nostdin', '-hide_banner', '-i', ref, '-af', 'ebur128=peak=true', '-f', 'null', '-'],
                   capture_output=True, text=True).stderr
I = [l for l in r.splitlines() if l.strip().startswith('I:')]; P = [l for l in r.splitlines() if l.strip().startswith('Peak:')]
print('평균 음량', I[-1].split(':')[1].strip() if I else '?', '/ 최대 피크', P[-1].split(':')[1].strip() if P else '?',
      '(유튜브 권장 -14 LUFS. 캡컷의 음량 정규화로 맞춘다)')
