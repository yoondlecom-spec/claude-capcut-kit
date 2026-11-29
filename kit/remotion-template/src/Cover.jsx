import React from 'react';
import {AbsoluteFill, Img, staticFile} from 'remotion';
import {ACCENT, FONT} from './Card';

// 캡컷 프로젝트 목록 표지: 영상 한 장면 + 제목. props: title, tag(예 "완성편집"), sub(예 "29:31 · 2026-11-06"), bgName(public/ 안 파일)
export const Cover = ({title, tag, sub, bgName}) => {
	const size = title.length > 14 ? 120 : title.length > 9 ? 150 : 180;
	return (
		<AbsoluteFill style={{fontFamily: FONT, background: '#111'}}>
			{bgName ? <Img src={staticFile(bgName)} style={{width: '100%', height: '100%', objectFit: 'cover'}} /> : null}
			<AbsoluteFill style={{background: 'linear-gradient(90deg, rgba(0,0,0,0.82) 0%, rgba(0,0,0,0.55) 45%, rgba(0,0,0,0.05) 100%)'}} />
			<div style={{position: 'absolute', left: 110, right: 110, bottom: 130}}>
				{tag ? <div style={{display: 'inline-block', background: ACCENT, color: '#111', fontSize: 56, fontWeight: 900,
					padding: '10px 30px', borderRadius: 14, marginBottom: 34}}>{tag}</div> : null}
				<div style={{fontSize: size, fontWeight: 900, color: 'white', lineHeight: 1.12, letterSpacing: -2,
					textShadow: '0 6px 24px rgba(0,0,0,0.6)', wordBreak: 'keep-all'}}>{title}</div>
				{sub ? <div style={{fontSize: 52, fontWeight: 700, color: 'rgba(255,255,255,0.85)', marginTop: 30}}>{sub}</div> : null}
			</div>
		</AbsoluteFill>
	);
};
