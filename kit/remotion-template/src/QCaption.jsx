import React from 'react';
import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {ACCENT, FONT, INK, ON_ACCENT, panelA} from './Card';

// 인터뷰 질문 표기: 화면 위 가운데 "Q." 배지 + 질문 한 줄. props: q(질문), n(번호, 선택)
export const QCaption = ({q, n}) => {
	const f = useCurrentFrame();
	const {fps, durationInFrames: N} = useVideoConfig();
	const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'};
	const enter = spring({frame: f, fps, config: {damping: 14, stiffness: 160}, durationInFrames: 22});
	const badge = spring({frame: f - 4, fps, config: {damping: 10, stiffness: 220}, durationInFrames: 20});
	const text = interpolate(f, [8, 20], [0, 1], clamp);
	const exit = interpolate(f, [N - 12, N], [1, 0], clamp);
	return (
		<AbsoluteFill style={{fontFamily: FONT, opacity: exit, alignItems: 'center'}}>
			<div style={{position: 'absolute', top: 56, display: 'flex', alignItems: 'center', gap: 22,
				transform: `translateY(${(1 - enter) * -40}px)`, opacity: Math.min(1, enter * 1.4),
				background: panelA(82), borderRadius: 20, padding: '16px 34px 16px 18px', maxWidth: 1600,
				boxShadow: '0 10px 30px rgba(0,0,0,0.35)'}}>
				<div style={{width: 76, height: 76, borderRadius: 16, background: ACCENT, color: ON_ACCENT, fontSize: 46, fontWeight: 900,
					display: 'flex', alignItems: 'center', justifyContent: 'center', transform: `scale(${0.4 + 0.6 * badge}) rotate(${(1 - badge) * -20}deg)`}}>Q.</div>
				<div style={{opacity: text, transform: `translateX(${(1 - text) * 20}px)`}}>
					{n ? <div style={{fontSize: 22, fontWeight: 700, color: ACCENT, letterSpacing: 2}}>QUESTION {n}</div> : null}
					<div style={{fontSize: 44, fontWeight: 800, color: INK, lineHeight: 1.2}}>{q}</div>
				</div>
			</div>
		</AbsoluteFill>
	);
};
