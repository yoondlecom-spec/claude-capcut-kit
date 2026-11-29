#!/usr/bin/env python3
"""효과음 합성(직접 만들어 저작권 걱정 없음).
  chapter : 휙 + 띵(챕터 영상용, 기존)
  whoosh  : 휙 — 장·장소 전환, 디졸브와 같이
  pop     : 톡 — 태그·카드·강조 문구가 뜰 때
  ding    : 띵 — 결과·감탄 하이라이트(펀치인 줌과 같이)
사용법: python3 sfx.py <출력.wav> [chapter|whoosh|pop|ding]
"""
import math, random, struct, sys, wave
SR = 48000
kind = sys.argv[2] if len(sys.argv) > 2 else 'chapter'
random.seed(7)


def whoosh(out, start=0, length=0.65, amp=0.55):
    y = 0.0
    for i in range(int(SR * length)):
        p = i / SR / length; fc = 400 + 4600 * math.sin(math.pi * min(p * 1.2, 1.0)) ** 2
        y += (1 - math.exp(-2 * math.pi * fc / SR)) * (random.uniform(-1, 1) - y)
        out[start + i] += amp * math.sin(math.pi * p) ** 1.5 * y


def bell(out, start, amp=0.22, decay=4.5, f=(1318.5, 1975.5, 2637), g=(1, 0.6, 0.15)):
    for i in range(len(out) - start):
        t = i / SR; env = min(t / 0.004, 1) * math.exp(-t * decay)
        out[start + i] += amp * env * sum(gg * math.sin(2 * math.pi * ff * t) for ff, gg in zip(f, g))


dur = {'chapter': 1.6, 'whoosh': 0.75, 'pop': 0.25, 'ding': 1.2}[kind]
out = [0.0] * int(SR * dur)
if kind == 'chapter':
    whoosh(out); bell(out, int(SR * 0.22))
elif kind == 'whoosh':
    whoosh(out, length=0.7)
elif kind == 'pop':
    for i in range(len(out)):  # 높은 음에서 빠르게 떨어지는 짧은 톡
        t = i / SR; f = 900 * math.exp(-t * 18) + 380; env = min(t / 0.002, 1) * math.exp(-t * 28)
        out[i] += 0.8 * env * math.sin(2 * math.pi * f * t)
elif kind == 'ding':
    bell(out, 0, amp=0.3, decay=3.2, f=(1567.98, 2349.3, 3135.96), g=(1, 0.5, 0.2))
pk = max(abs(v) for v in out) or 1; out = [v / pk * 0.7 for v in out]
with wave.open(sys.argv[1], 'w') as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(b''.join(struct.pack('<h', int(v * 32767)) for v in out))
print('효과음:', sys.argv[1], kind)
