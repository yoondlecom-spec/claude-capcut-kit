import React from 'react';
import {AbsoluteFill, Img, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {ACCENT, FONT} from './Card';

// 챕터 구분 카드: 왼쪽 아래(자막 바로 위)에 3초 동안 번호와 제목을 띄운다
export const ChapterCard = ({num, title, bg}) => {
	const frame = useCurrentFrame();
	const {fps, durationInFrames} = useVideoConfig();
	const sp = (delay, cfg = {damping: 200}) => spring({frame: frame - delay, fps, config: cfg, durationInFrames: 18});
	const bar = sp(0);
	const text = sp(5);
	const line = sp(12);
	const exit = interpolate(frame, [durationInFrames - 14, durationInFrames], [1, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
	const slide = interpolate(text, [0, 1], [-40, 0]);
	return (
		<AbsoluteFill style={{fontFamily: FONT}}>
			{bg ? <Img src={bg} style={{width: '100%', height: '100%', objectFit: 'cover'}} /> : null}
			<div style={{position: 'absolute', left: 0, top: 650, width: 1100, height: 260, opacity: exit * Math.min(bar * 1.5, 1),
				background: 'linear-gradient(90deg, rgba(10,12,16,0.78) 0%, rgba(10,12,16,0.55) 55%, rgba(10,12,16,0) 100%)'}} />
			<div style={{position: 'absolute', left: 90, top: 690, opacity: exit}}>
				<div style={{display: 'flex', alignItems: 'stretch', gap: 26}}>
					<div style={{width: 12, borderRadius: 6, background: ACCENT, transform: `scaleY(${bar})`, transformOrigin: 'bottom'}} />
					<div style={{opacity: text, transform: `translateX(${slide}px)`}}>
						<div style={{fontSize: 30, fontWeight: 700, color: ACCENT, letterSpacing: 4}}>CHAPTER</div>
						<div style={{display: 'flex', alignItems: 'baseline', gap: 22, marginTop: 2}}>
							<div style={{fontSize: 96, fontWeight: 800, color: ACCENT, lineHeight: 1}}>{num}</div>
							<div style={{fontSize: 64, fontWeight: 800, color: 'white', lineHeight: 1.1, letterSpacing: -1}}>{title}</div>
						</div>
					</div>
				</div>
				<div style={{height: 4, borderRadius: 2, background: ACCENT, marginTop: 18, marginLeft: 38, width: interpolate(line, [0, 1], [0, 620])}} />
			</div>
		</AbsoluteFill>
	);
};
