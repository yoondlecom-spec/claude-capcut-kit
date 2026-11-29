import React from 'react';
import {AbsoluteFill, Img, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {ACCENT, FONT} from './Card';

// 클립 사이에 끼워 넣는 전체 화면 챕터 영상.
// 배경은 바로 다음 장면 정지 화면: 선명 → 흐리고 어둡게 → (글자) → 다시 선명하게 돌아가며 다음 클립으로 이어진다.
export const ChapterFull = ({num, title, bg, bgName}) => {
	const src = bgName ? staticFile(bgName) : bg;  // 렌더링 때는 public 폴더의 파일 이름으로 받는다
	const frame = useCurrentFrame();
	const {fps, durationInFrames: N} = useVideoConfig();
	const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'};
	const veil = interpolate(frame, [0, 9, N - 14, N - 2], [0, 1, 1, 0], clamp);      // 흐림·어둡게 정도
	const zoom = interpolate(frame, [0, N], [1.06, 1.0], clamp);
	const sp = (d) => spring({frame: frame - d, fps, config: {damping: 16, stiffness: 140}});
	const out = interpolate(frame, [N - 16, N - 6], [1, 0], clamp);
	const eyebrow = sp(5), number = sp(8), name = sp(13), line = sp(18);
	return (
		<AbsoluteFill style={{fontFamily: FONT, background: 'black'}}>
			<Img src={src} style={{width: '100%', height: '100%', objectFit: 'cover', transform: `scale(${zoom})`,
				filter: `blur(${veil * 22}px) brightness(${1 - veil * 0.55})`}} />
			<AbsoluteFill style={{background: 'radial-gradient(ellipse at center, rgba(0,0,0,0) 30%, rgba(0,0,0,0.45) 100%)', opacity: veil}} />
			<AbsoluteFill style={{alignItems: 'center', justifyContent: 'center', opacity: out}}>
				<div style={{fontSize: 34, fontWeight: 700, color: ACCENT, letterSpacing: 12, opacity: eyebrow,
					transform: `translateY(${interpolate(eyebrow, [0, 1], [16, 0])}px)`}}>CHAPTER</div>
				<div style={{fontSize: 210, fontWeight: 800, color: ACCENT, lineHeight: 1, marginTop: 6, opacity: Math.min(number, 1),
					transform: `scale(${interpolate(number, [0, 1], [0.7, 1])})`}}>{num}</div>
				<div style={{fontSize: 84, fontWeight: 800, color: 'white', marginTop: 18, letterSpacing: -1, opacity: Math.min(name, 1),
					transform: `translateY(${interpolate(name, [0, 1], [24, 0])}px)`, textShadow: '0 4px 24px rgba(0,0,0,0.5)'}}>{title}</div>
				<div style={{height: 6, borderRadius: 3, background: ACCENT, marginTop: 30, width: interpolate(line, [0, 1], [0, 420])}} />
			</AbsoluteFill>
		</AbsoluteFill>
	);
};
