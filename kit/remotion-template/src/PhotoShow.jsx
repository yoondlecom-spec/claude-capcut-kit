import React from 'react';
import {AbsoluteFill, Img, interpolate, Sequence, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {ACCENT, FONT} from './Card';

// 사진 슬라이드쇼(켄번스 줌·팬 + 겹쳐 사라지기). 세로 사진은 흐린 배경 위에 가운데 놓는다.
// props: photos [{name, portrait}], per(사진당 프레임), fade(겹침 프레임), title / sub(선택: 첫 장 위 글자)
const Slide = ({name, portrait, i, per, fade}) => {
	const f = useCurrentFrame();
	const len = per + fade;
	const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'};
	const op = interpolate(f, [0, fade, len - fade, len], [i === 0 ? 1 : 0, 1, 1, 0], clamp);
	const zin = i % 2 === 0;
	const z = interpolate(f, [0, len], zin ? [1.0, 1.12] : [1.12, 1.0]);
	const dx = interpolate(f, [0, len], (i % 3 === 0 ? [-2, 2] : i % 3 === 1 ? [2, -2] : [0, 0]));
	const src = staticFile(name);
	return (
		<AbsoluteFill style={{opacity: op, background: 'black'}}>
			{portrait && <Img src={src} style={{position: 'absolute', width: '100%', height: '100%', objectFit: 'cover', filter: 'blur(40px) brightness(0.5)', transform: 'scale(1.2)'}} />}
			<Img src={src} style={{width: '100%', height: '100%', objectFit: portrait ? 'contain' : 'cover',
				transform: `scale(${z}) translateX(${dx}%)`}} />
		</AbsoluteFill>
	);
};

export const PhotoShow = ({photos, per = 66, fade = 12, title, sub}) => {
	const f = useCurrentFrame();
	const {durationInFrames: N} = useVideoConfig();
	const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'};
	const tOp = interpolate(f, [8, 20, per - 6, per + 6], [0, 1, 1, 0], clamp);
	const end = interpolate(f, [N - 10, N], [1, 0], clamp);
	return (
		<AbsoluteFill style={{background: 'black', fontFamily: FONT, opacity: end}}>
			{photos.map((p, i) => (
				<Sequence key={p.name} from={i * per} durationInFrames={per + fade}>
					<Slide {...p} i={i} per={per} fade={fade} />
				</Sequence>
			))}
			{title && (
				<AbsoluteFill style={{justifyContent: 'flex-end', padding: '0 0 110px 120px', opacity: tOp}}>
					<div style={{display: 'flex', alignItems: 'center', gap: 14}}>
						<div style={{width: 10, height: 34, borderRadius: 5, background: ACCENT}} />
						<div style={{fontSize: 30, fontWeight: 700, color: ACCENT, letterSpacing: 1}}>{sub}</div>
					</div>
					<div style={{fontSize: 76, fontWeight: 800, color: 'white', marginTop: 8, textShadow: '0 4px 24px rgba(0,0,0,0.6)'}}>{title}</div>
				</AbsoluteFill>
			)}
		</AbsoluteFill>
	);
};
