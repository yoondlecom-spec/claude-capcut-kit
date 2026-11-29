#!/usr/bin/env python3
"""LUT 3종(.cube, 33단계)을 만든다. 아래 값은 첫 사용처인 머그컵 영상 기준 — 새 영상은 signalstats로 화면을 재고 세 함수의 값을 맞춘다.

머그컵 영상 화면 분석: 평균 밝기 100/255(약간 어둡고 밋밋), 채도 7~10(거의 무채색), 이미 약간 따뜻함.
  A 따뜻한캠핑: 은은한 S커브 + 채도 +12% + 중간톤 살짝 올림
  B 필름매트: 검정 띄움 + 하이라이트 부드럽게 + 그림자 청록/밝은 곳 따뜻하게 + 채도 -5%
  C 선명한리뷰: 강한 S커브 + 채도 +20% + 붉은 기 조금 빼서 금속감을 깨끗하게
사용법: python3 luts.py <work_dir>  → <work_dir>/lut/*.cube (영상 분석 결과에 맞춰 세 함수의 값을 조정해서 쓴다)
"""
import math, os, sys

HERE = sys.argv[1] if len(sys.argv) > 1 else os.getcwd()  # work_dir
OUT = os.path.join(HERE, 'lut')
N = 33


def s_curve(x, k):  # k: 대비 세기 (0이면 그대로)
    return x + k * (x - x * x) * (2 * x - 1) * -1 if k else x


def lift_gamma_gain(x, lift=0.0, gamma=1.0, gain=1.0):
    x = max(0.0, min(1.0, x))
    return lift + (gain - lift) * (x ** (1.0 / gamma))


def saturate(r, g, b, amt):
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    return [y + (c - y) * amt for c in (r, g, b)]


def look_A(r, g, b):
    r, g, b = (lift_gamma_gain(s_curve(c, 0.35), 0.0, 1.06, 1.0) for c in (r, g, b))
    r, g, b = saturate(r, g, b, 1.12)
    return r * 1.01, g, b * 0.99


def look_B(r, g, b):
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    sh, hi = (1 - y) ** 2, y ** 2               # 그림자/밝은 곳 가중치
    r, g, b = r - 0.025 * sh + 0.02 * hi, g + 0.005 * sh, b + 0.025 * sh - 0.02 * hi
    r, g, b = (lift_gamma_gain(s_curve(c, 0.2), 0.06, 1.03, 0.95) for c in (r, g, b))
    return saturate(r, g, b, 0.95)


def look_C(r, g, b):
    r, g, b = (s_curve(c, 0.6) for c in (r, g, b))
    r, g, b = saturate(r, g, b, 1.20)
    return r * 0.975, g * 1.0, b * 1.03


def write(name, fn, title):
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, name), 'w') as f:
        f.write(f'TITLE "{title}"\nLUT_3D_SIZE {N}\nDOMAIN_MIN 0.0 0.0 0.0\nDOMAIN_MAX 1.0 1.0 1.0\n')
        for bi in range(N):          # .cube는 빨강이 가장 빨리 바뀐다
            for gi in range(N):
                for ri in range(N):
                    r, g, b = fn(ri / (N - 1), gi / (N - 1), bi / (N - 1))
                    f.write(' '.join(f'{max(0.0, min(1.0, c)):.6f}' for c in (r, g, b)) + '\n')


write('A_따뜻한캠핑.cube', look_A, 'Mug Warm Camping')
write('B_필름매트.cube', look_B, 'Mug Film Matte')
write('C_선명한리뷰.cube', look_C, 'Mug Crisp Review')
print('LUT 3종 생성:', sorted(os.listdir(OUT)))
