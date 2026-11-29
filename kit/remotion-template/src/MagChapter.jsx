import React from 'react';
import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';

// 캠핑장 리뷰 '여행 잡지' 스타일 챕터 표지(왼쪽 아래 띠). 2026-11-14 렌더본(RvCh1·3·4·5)에서 빠진 2번을 맥에서 같은 모양으로 새로 만든 것.
// 색: 아이보리 #F6F0E2 / 숲 초록 #2F5D46 / 겨자 #E8A33D / 주황 #DE6A3A / 잉크 #1F2A24
const FONT = '"Noto Sans KR", "Apple SD Gothic Neo", "Malgun Gothic", sans-serif';
const C = {paper: '#F6F0E2', green: '#2F5D46', mustard: '#E8A33D', orange: '#DE6A3A', ink: '#1F2A24'};
const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'};
const ICON = {
	pin: 'M24 44 C12 30 10 24 10 18 a14 14 0 1 1 28 0 C38 24 36 30 24 44 Z M24 13 a5 5 0 1 0 0.1 0',
	home: 'M6 24 L24 8 L42 24 M12 22 L12 40 L36 40 L36 22 M21 40 L21 29 L27 29 L27 40',
};

export const MagChapter = ({n = '02', total = 5, title = '개별 편의동', icon = 'home'}) => {
	const f = useCurrentFrame();
	const {fps, durationInFrames: N} = useVideoConfig();
	const enter = spring({frame: f, fps, config: {damping: 200}, durationInFrames: 16});
	const exit = interpolate(f, [N - 12, N], [1, 0], clamp);
	const tape = spring({frame: f - 6, fps, config: {damping: 12, mass: 0.7}});
	const rule = interpolate(f, [16, 36], [0, 1], clamp);
	const ip = interpolate(f, [10, 30], [0, 1], clamp);
	const txt = interpolate(f, [12, 22], [0, 1], clamp);
	return (
		<AbsoluteFill style={{fontFamily: FONT, opacity: exit}}>
			<div style={{position: 'absolute', left: 90, top: 680, transform: `translateX(${(1 - enter) * -560}px)`, display: 'flex', filter: 'drop-shadow(0 6px 10px rgba(0,0,0,0.35))'}}>
				<div style={{width: 200, height: 164, background: C.green, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', lineHeight: 1}}>
					<div style={{fontSize: 24, fontWeight: 800, color: C.mustard, letterSpacing: 5, marginBottom: 6}}>SECTION</div>
					<div style={{fontSize: 96, fontWeight: 900, color: '#FFFFFF'}}>{n}</div>
				</div>
				<div style={{width: 520, height: 164, background: C.paper, position: 'relative', padding: '28px 30px 0 30px', boxSizing: 'border-box'}}>
					<div style={{display: 'flex', alignItems: 'center', opacity: txt}}>
						<svg width={34} height={34} viewBox="0 0 48 48" style={{overflow: 'visible', marginRight: 14}}>
							<path d={ICON[icon] || ICON.pin} fill="none" stroke={C.orange} strokeWidth={4} strokeLinecap="round" strokeLinejoin="round" pathLength={1} strokeDasharray={1} strokeDashoffset={1 - ip} />
						</svg>
						<div style={{fontSize: 24, fontWeight: 800, color: C.orange, letterSpacing: 5}}>REVIEW</div>
						<div style={{flex: 1}} />
						<div style={{fontSize: 24, fontWeight: 700, color: C.green, letterSpacing: 2}}>{n} / {String(total).padStart(2, '0')}</div>
					</div>
					<div style={{fontSize: 68, fontWeight: 900, color: C.ink, letterSpacing: -1, marginTop: 10, lineHeight: 1.1, opacity: txt, transform: `translateY(${interpolate(f, [12, 24], [14, 0], clamp)}px)`}}>{title}</div>
					<div style={{position: 'absolute', left: 30, bottom: 26, height: 6, width: 420 * rule, background: C.mustard}} />
				</div>
				<div style={{position: 'absolute', left: -26, top: -44, width: 112, height: 44, background: C.mustard, opacity: 0.92, transform: `rotate(-32deg) scale(${tape})`, transformOrigin: 'center'}} />
			</div>
		</AbsoluteFill>
	);
};
