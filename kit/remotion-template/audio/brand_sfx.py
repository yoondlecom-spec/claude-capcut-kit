#!/usr/bin/env python3
"""브랜드 세트 기본판 효과음 만들기 (파이썬 기본 기능만, 저작권 걱정 없는 합성음).
src/brand_timing.json의 시각(프레임)에 맞춰 audio/<컴포지션>.wav를 만든다.
  python audio/brand_sfx.py          → audio/BrandIntro.wav 등 7개
render.py full ... --sfx audio/BrandIntro.wav 로 영상에 붙이고, 투명 오버레이(.mov)는 같은 이름 wav를 캡컷에 같은 시작점으로 넣는다.
"""
import json, math, os, random, struct, wave

SR, FPS = 48000, 30
HERE = os.path.dirname(os.path.abspath(__file__))
T = json.load(open(os.path.join(HERE, '..', 'src', 'brand_timing.json'), encoding='utf-8'))
rnd = random.Random(7)


def buf(frames):
    return [0.0] * int(frames / FPS * SR + SR * 0.2)


def add(b, at_frame, snd, gain=1.0):
    i0 = int(at_frame / FPS * SR)
    for i, v in enumerate(snd):
        if 0 <= i0 + i < len(b):
            b[i0 + i] += v * gain


def lowpass(x, a):
    y, p = [], 0.0
    for v in x:
        p += a * (v - p); y.append(p)
    return y


def thud(dur=0.45):  # 쿵: 낮은 음이 떨어지며 사라짐 + 짧은 잡음
    n = int(SR * dur); out = []
    ph = 0.0
    for i in range(n):
        t = i / SR
        f = 55 + 70 * math.exp(-t * 18)
        ph += 2 * math.pi * f / SR
        out.append(math.sin(ph) * math.exp(-t * 7) + (rnd.random() * 2 - 1) * 0.35 * math.exp(-t * 60))
    return lowpass(out, 0.25)


def tak(dur=0.12):  # 탁: 짧고 건조한 두드림
    n = int(SR * dur)
    noise = [(rnd.random() * 2 - 1) * math.exp(-i / SR * 45) for i in range(n)]
    lp = lowpass(noise, 0.35)
    return [v * 1.6 + 0.4 * math.sin(2 * math.pi * 900 * i / SR) * math.exp(-i / SR * 60) for i, v in enumerate(lp)]


def whoosh(dur=0.5):  # 휙: 잡음이 커졌다 작아짐
    n = int(SR * dur); out = []
    for i in range(n):
        t = i / n
        out.append((rnd.random() * 2 - 1) * math.sin(math.pi * t) ** 2)
    return lowpass(lowpass(out, 0.12), 0.2)


def pop(dur=0.1):  # 뽁: 위로 올라가는 짧은 음
    n = int(SR * dur); out = []; ph = 0.0
    for i in range(n):
        t = i / SR
        ph += 2 * math.pi * (500 + 2500 * t / dur) / SR
        out.append(math.sin(ph) * math.exp(-t * 30))
    return out


def ding(dur=0.6):  # 띵: 맑은 종소리
    n = int(SR * dur)
    return [(math.sin(2 * math.pi * 1320 * i / SR) + 0.4 * math.sin(2 * math.pi * 2640 * i / SR)) * math.exp(-i / SR * 6) * 0.6 for i in range(n)]


def save(name, b, peak_db=-3.0, drive=1.6):
    pk = max(1e-6, max(abs(v) for v in b))
    b = [math.tanh(drive * v / pk) for v in b]  # 부드럽게 눌러 소리를 키운다(목표 약 -16~-13 LUFS)
    g = 10 ** (peak_db / 20) / max(1e-6, max(abs(v) for v in b))
    path = os.path.join(HERE, name + '.wav')
    with wave.open(path, 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(b''.join(struct.pack('<hh', int(v * g * 32767), int(v * g * 32767)) for v in b))
    print('만듦:', path)


if __name__ == '__main__':
    name_len = 0
    try:
        name_len = len(json.load(open(os.path.join(HERE, '..', 'src', 'brand.json'), encoding='utf-8')).get('name', ''))
    except FileNotFoundError:
        name_len = 5
    t = T['intro']; b = buf(t['len'])
    add(b, t['logo'] - 6, whoosh(0.25), 0.4); add(b, t['logo'], thud(), 1.0)
    for i in range(name_len):
        add(b, t['name'] + i * t['step'], tak(), 0.55)
    add(b, t['slogan'], whoosh(0.4), 0.35)
    save('BrandIntro', b)

    b = buf(T['nametag']['len']); add(b, 0, whoosh(0.35), 0.5); add(b, 6, pop(), 0.6); save('BrandNameTag', b)

    t = T['chapter']; b = buf(t['len']); add(b, t['num'], thud(), 1.0); add(b, t['title'], whoosh(0.3), 0.35); save('BrandChapter', b)

    t = T['stinger']; b = buf(t['len']); add(b, t['inStart'], whoosh(0.4), 0.9); add(b, t['full'], tak(), 0.7); add(b, t['outStart'], whoosh(0.3), 0.6); save('BrandStinger', b)

    t = T['ending']; b = buf(t['len']); add(b, t['logo'], thud(), 1.0); add(b, t['head'], whoosh(0.35), 0.4); add(b, t['press'], pop(), 0.8); add(b, t['press'] + 3, ding(), 0.5)
    add(b, t['slots'], whoosh(0.3), 0.3); save('BrandEnding', b)

    t = T['sh_intro']; b = buf(t['len']); add(b, t['logo'], thud(), 1.0)
    for i in range(name_len):
        add(b, t['name'] + i * t['step'], tak(), 0.5)
    save('BrandShortsIntro', b)

    t = T['sh_outro']; b = buf(t['len']); add(b, t['logo'], thud(), 1.0); add(b, t['head'], whoosh(0.3), 0.4); add(b, t['press'], pop(), 0.8); add(b, t['press'] + 3, ding(), 0.5)
    save('BrandShortsOutro', b)
