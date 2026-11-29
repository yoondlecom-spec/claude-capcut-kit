import React from 'react';
import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {ACCENT, FONT} from './Card';

// 여행 브이로그용 장소·날짜 태그: 패널 없이 글자와 가는 선만(영상을 가리지 않게). 왼쪽 위.
// props: day(예: "DAY 1 · 10.16 (금)"), place(큰 글자), sub(작은 글자, 선택)
export const PlaceTag = ({day, place, sub}) => {
	const f = useCurrentFrame();
	const {fps, durationInFrames: N} = useVideoConfig();
	const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'};
	const enter = spring({frame: f, fps, config: {damping: 200}, durationInFrames: 20});
	const line = interpolate(f, [0, 18], [0, 1], clamp);
	const exit = interpolate(f, [N - 14, N], [1, 0], clamp);
	const shadow = '0 2px 12px rgba(0,0,0,0.65), 0 0 2px rgba(0,0,0,0.5)';
	return (
		<AbsoluteFill style={{fontFamily: FONT, opacity: exit}}>
			<div style={{position: 'absolute', left: 110, top: 96, transform: `translateX(${(1 - enter) * -40}px)`, opacity: enter}}>
				<div style={{fontSize: 30, fontWeight: 800, color: ACCENT, letterSpacing: 1.5, textShadow: shadow}}>{day}</div>
				<div style={{height: 3, width: 220 * line, background: ACCENT, margin: '10px 0 14px', borderRadius: 2, boxShadow: '0 1px 6px rgba(0,0,0,0.5)'}} />
				<div style={{fontSize: 64, fontWeight: 800, color: 'white', letterSpacing: -1, textShadow: shadow}}>{place}</div>
				{sub ? <div style={{fontSize: 30, fontWeight: 600, color: 'rgba(255,255,255,0.85)', marginTop: 6, textShadow: shadow}}>{sub}</div> : null}
			</div>
		</AbsoluteFill>
	);
};
