import React from 'react';
import {AbsoluteFill, Img, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {useTheme} from './theme';

// 색·글꼴은 테마(theme.jsx)의 CSS 변수를 쓴다. var()의 두 번째 값은 테마가 없을 때(감싸지 않은 렌더) 쓰는 기본 디자인이다.
export const FONT = 'var(--font, NotoSansKRLocal, "Apple SD Gothic Neo", sans-serif)';
export const ACCENT = 'var(--accent, #FFC24A)';
export const INK = 'var(--ink, white)';
export const ON_ACCENT = 'var(--on-accent, white)';
export const BAD = 'var(--bad, #FF6B5E)';
// 글자색(ink)·강조색·패널색에 투명도를 준 색. 예: inkA(62) = 글자색 62%
export const inkA = (pct) => `color-mix(in srgb, var(--ink, white) ${pct}%, transparent)`;
export const accentA = (pct) => `color-mix(in srgb, var(--accent, #FFC24A) ${pct}%, transparent)`;
export const panelA = (pct) => `color-mix(in srgb, var(--panel-base, rgb(14,16,20)) ${pct}%, transparent)`;
export const MUTED = inkA(62);
export const PANEL = 'color-mix(in srgb, var(--panel-base, rgb(14,16,20)) var(--panel-a, 80%), transparent)';

// 카드 공통: 옆에서 미끄러져 들어오고 끝에서 사라진다. bg가 있으면 미리보기용 배경을 깐다.
// 움직임(부드러움·거리·프레임 수)과 모서리·그림자는 테마 값을 따른다.
export const CardShell = ({eyebrow, title, width = 640, bg, side = 'left', children}) => {
	const frame = useCurrentFrame();
	const {fps, durationInFrames} = useVideoConfig();
	const T = useTheme();
	const enter = spring({frame, fps, config: {damping: T.motion.damping}, durationInFrames: T.motion.enterFrames});
	const exit = interpolate(frame, [durationInFrames - T.motion.exitFrames, durationInFrames], [1, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
	const x = interpolate(enter, [0, 1], [side === 'right' ? T.motion.slide : -T.motion.slide, 0]);  // 놓인 쪽 바깥에서 들어온다
	return (
		<AbsoluteFill style={{fontFamily: FONT}}>
			{bg ? <Img src={bg} style={{width: '100%', height: '100%', objectFit: 'cover'}} /> : null}
			<div
				style={{
					position: 'absolute', left: side === 'right' ? 1920 - 80 - width : 80, top: 80, width, padding: '30px 36px 32px',
					borderRadius: 'var(--radius, 22px)', background: PANEL,
					boxShadow: 'var(--shadow, 0 18px 50px rgba(0,0,0,0.35))', border: `1px solid ${inkA(8)}`,
					opacity: enter * exit, transform: `translateX(${x}px)`, color: INK,
				}}
			>
				<div style={{display: 'flex', alignItems: 'center', gap: 12, marginBottom: 6}}>
					<div style={{width: 8, height: 26, borderRadius: 4, background: ACCENT}} />
					<div style={{fontSize: 24, fontWeight: 700, color: ACCENT, letterSpacing: 0.5}}>{eyebrow}</div>
				</div>
				<div style={{fontSize: 46, fontWeight: 800, letterSpacing: -0.5, marginBottom: 24}}>{title}</div>
				{children}
			</div>
		</AbsoluteFill>
	);
};

// 등장 순서를 늦추는 0→1 값 (튀는 정도는 테마의 stagger)
export const useStagger = (delay) => {
	const frame = useCurrentFrame();
	const {fps} = useVideoConfig();
	const T = useTheme();
	return spring({frame: frame - delay, fps, config: T.stagger});
};
