import React from 'react';
import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {ACCENT, FONT, INK, PANEL, inkA} from './Card';

// 협찬·광고 표기: 오른쪽 위 작은 띠. props: label(예 "유료 광고 포함"), sub(예 "얌트커피 제품 제공", 선택)
export const AdTag = ({label, sub}) => {
	const f = useCurrentFrame();
	const {fps, durationInFrames: N} = useVideoConfig();
	const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'};
	const enter = spring({frame: f, fps, config: {damping: 200}, durationInFrames: 16});
	const exit = interpolate(f, [N - 12, N], [1, 0], clamp);
	return (
		<AbsoluteFill style={{fontFamily: FONT, opacity: exit}}>
			<div style={{position: 'absolute', right: 70, top: 64, opacity: enter, transform: `translateY(${(1 - enter) * -16}px)`,
				background: PANEL, borderRadius: 14, padding: '14px 24px', display: 'flex', alignItems: 'center', gap: 14}}>
				<div style={{width: 12, height: 12, borderRadius: 6, background: ACCENT}} />
				<div>
					<div style={{fontSize: 30, fontWeight: 800, color: INK}}>{label}</div>
					{sub ? <div style={{fontSize: 22, fontWeight: 600, color: inkA(72), marginTop: 4}}>{sub}</div> : null}
				</div>
			</div>
		</AbsoluteFill>
	);
};
