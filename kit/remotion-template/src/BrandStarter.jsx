// 브랜드 세트 기본판 "도장" — 내 채널 이름·로고·색으로 인트로·이름표·구석 로고·챕터·전환·엔딩·쇼츠 인트로/아웃트로를 만든다.
// 값은 src/brand.json(브랜드 세트 스킬이 만들어 줌), 시각은 src/brand_timing.json(효과음 스크립트 audio/brand_sfx.py와 같이 씀).
// 영상마다 바뀌는 글자(챕터 제목·엔딩 문구)는 props로 넣는다. 비워도 쓸 수 있는 기본판이 나온다.
import React from 'react';
import {AbsoluteFill, Img, interpolate, random, staticFile, useCurrentFrame, useVideoConfig, Easing} from 'remotion';
import {ensureFont} from './fontpick';
import BRAND from './brand.json';
import T from './brand_timing.json';

const C = {bg: '#F1E7D3', ink: '#1E2A22', accent: '#D9682B', ...(BRAND.colors || {})};
const dark = (hex) => {
	const n = parseInt(hex.replace('#', '').slice(0, 6), 16);
	return ((n >> 16) * 299 + ((n >> 8) & 255) * 587 + (n & 255) * 114) / 1000 < 128;
};
const PAPER_DARK = dark(C.bg);
const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'};
const ease = Easing.bezier(0.22, 1, 0.36, 1);
const chars = (s) => Array.from(s || '');

// 도장 움직임: at 프레임에 찍힌다(위에서 커진 채 떨어져 1로, 찍힌 뒤 살짝 눌렸다 복원)
export const stamp = (f, at, {from = 1.9, dur = 7, rot = 0} = {}) => {
	if (f < at - dur) return {s: from, o: 0, r: rot, lift: 1};
	if (f < at) {
		const t = (f - (at - dur)) / dur, e = t * t;
		return {s: from + (1 - from) * e, o: Math.min(1, t * 4), r: rot * (1 - e), lift: 1 - e};
	}
	const k = f - at;
	return {s: 1 - 0.07 * Math.exp(-k / 2.2) * Math.cos(k * 1.1), o: 1, r: 0, lift: 0};
};
// 찍힌 순간 화면 흔들림
const shake = (f, hits) => {
	let x = 0, y = 0;
	for (const [at, amp] of hits) {
		const k = f - at;
		if (k < 0 || k > 12) continue;
		const a = amp * Math.exp(-k / 2.6);
		x += (random(`x${at}-${f}`) * 2 - 1) * a;
		y += (random(`y${at}-${f}`) * 2 - 1) * a;
	}
	return `translate(${x}px, ${y}px)`;
};
const Stamped = ({f, at, opt, style, children}) => {
	const st = stamp(f, at, opt);
	const sh = `drop-shadow(0px ${3 + 40 * st.lift}px ${4 + 30 * st.lift}px rgba(0,0,0,${0.3 - 0.12 * st.lift}))`;
	return <div style={{position: 'absolute', ...style, opacity: st.o, transform: `scale(${st.s}) rotate(${st.r}deg)`, filter: sh}}>{children}</div>;
};

// 배경: 바탕색 + 천천히 움직이는 결 + 가장자리 그늘
const Paper = ({f, children}) => {
	const {width: w, height: h} = useVideoConfig();
	const gx = (Math.floor(f / 2) * 37) % 200, gy = (Math.floor(f / 2) * 53) % 200;
	return (
		<AbsoluteFill style={{background: C.bg, overflow: 'hidden'}}>
			<svg width={w + 200} height={h + 200} style={{position: 'absolute', left: -gx, top: -gy, opacity: PAPER_DARK ? 0.1 : 0.16, mixBlendMode: PAPER_DARK ? 'screen' : 'multiply'}}>
				<filter id="grain"><feTurbulence type="fractalNoise" baseFrequency="0.85" numOctaves="2" seed="3" /><feColorMatrix type="saturate" values="0" /></filter>
				<rect width="100%" height="100%" filter="url(#grain)" />
			</svg>
			<AbsoluteFill style={{background: `radial-gradient(ellipse at 50% 45%, rgba(0,0,0,0) 55%, rgba(0,0,0,${PAPER_DARK ? 0.45 : 0.18}) 100%)`}} />
			{children}
		</AbsoluteFill>
	);
};

// 로고: brand.json의 logo가 있으면 그 그림, 없으면 첫 글자 동그라미
const Logo = ({size}) => BRAND.logo ? (
	<Img src={staticFile(BRAND.logo)} style={{width: size, height: size, objectFit: 'contain'}} />
) : (
	<div style={{width: size, height: size, borderRadius: '50%', background: C.ink, border: `${size * 0.05}px solid ${C.accent}`, display: 'flex', alignItems: 'center', justifyContent: 'center',
		color: C.bg, fontSize: size * 0.46, fontWeight: 900, fontFamily: ensureFont(BRAND.font)}}>{chars(BRAND.name)[0] || '★'}</div>
);

// 채널 이름: 글자마다 하나씩 도장
const NameStamps = ({f, at, step, size, color = C.ink, top, left = 0, right = 0}) => {
	const cs = chars(BRAND.name);
	return (
		<div style={{position: 'absolute', top, left, right, display: 'flex', justifyContent: 'center', gap: size * 0.04}}>
			{cs.map((c, i) => {
				const st = stamp(f, at + i * step, {from: 2.2, dur: 6, rot: (random(`r${i}`) - 0.5) * 14});
				return <span key={i} style={{display: 'inline-block', minWidth: c === ' ' ? size * 0.3 : 0, fontSize: size, fontWeight: 900, color, fontFamily: ensureFont(BRAND.font), lineHeight: 1,
					opacity: st.o, transform: `scale(${st.s}) rotate(${st.r}deg)`}}>{c}</span>;
			})}
		</div>
	);
};
const fitSize = (n, width, max) => Math.min(max, Math.floor(width / Math.max(1, n) / 1.02));

const Slogan = ({f, at, size, top}) => {
	if (!BRAND.slogan) return null;
	const k = interpolate(f, [at, at + 14], [0, 1], {...clamp, easing: ease});
	return (
		<div style={{position: 'absolute', top, left: 0, right: 0, display: 'flex', justifyContent: 'center'}}>
			<div style={{fontSize: size, fontWeight: 700, color: C.ink, fontFamily: ensureFont(BRAND.font), opacity: k, transform: `translateY(${(1 - k) * 24}px)`, letterSpacing: '0.04em'}}>{BRAND.slogan}</div>
			<div style={{position: 'absolute', top: size * 1.35, height: 6, width: `${k * 30}%`, background: C.accent, borderRadius: 3}} />
		</div>
	);
};

const fadeOut = (f, len, n = 8) => interpolate(f, [len - n, len], [1, 0], clamp);

// ── 1. 본편 인트로 (16:9, 5초)
export const BrandIntro = () => {
	const f = useCurrentFrame(); const t = T.intro;
	const cs = chars(BRAND.name);
	const size = fitSize(cs.length, 1500, 190);
	const hits = [[t.logo, 14], ...cs.map((_, i) => [t.name + i * t.step, 4])];
	return (
		<Paper f={f}>
			<AbsoluteFill style={{transform: shake(f, hits), opacity: fadeOut(f, t.len)}}>
				<Stamped f={f} at={t.logo} opt={{from: 2.4, dur: 9, rot: -8}} style={{left: 960 - 160, top: 120}}><Logo size={320} /></Stamped>
				<NameStamps f={f} at={t.name} step={t.step} size={size} top={500} />
				<Slogan f={f} at={t.slogan} size={54} top={500 + size + 50} />
			</AbsoluteFill>
		</Paper>
	);
};

// ── 2. 이름표 (투명, 왼쪽 아래)
export const BrandNameTag = ({line = ''}) => {
	const f = useCurrentFrame(); const t = T.nametag;
	const k = interpolate(f, [0, 14], [0, 1], {...clamp, easing: ease}) * interpolate(f, [t.len - 12, t.len], [1, 0], clamp);
	const txt = interpolate(f, [8, 20], [0, 1], clamp);
	return (
		<AbsoluteFill>
			<div style={{position: 'absolute', left: 90, bottom: 130, display: 'flex', alignItems: 'center', gap: 22, padding: '18px 40px 18px 18px', borderRadius: 999,
				background: C.ink, boxShadow: '0 14px 40px rgba(0,0,0,0.35)', opacity: k, transform: `translateX(${(1 - k) * -80}px)`}}>
				<div style={{transform: `scale(${stamp(f, 6, {from: 1.8, dur: 6}).s})`}}><Logo size={104} /></div>
				<div style={{opacity: txt, fontFamily: ensureFont(BRAND.font)}}>
					<div style={{fontSize: 52, fontWeight: 900, color: dark(C.ink) ? '#fff' : '#111', lineHeight: 1.1}}>{BRAND.name}</div>
					<div style={{fontSize: 30, fontWeight: 600, color: C.accent, marginTop: 6}}>{line || BRAND.slogan}</div>
				</div>
			</div>
		</AbsoluteFill>
	);
};

// ── 3. 구석 로고 (투명, 오른쪽 위, 반복용)
export const BrandBug = () => {
	const f = useCurrentFrame();
	const k = interpolate(f, [0, 20], [0, 0.88], clamp);
	return (
		<AbsoluteFill>
			<div style={{position: 'absolute', right: 56, top: 44, opacity: k, filter: 'drop-shadow(0 4px 10px rgba(0,0,0,0.35))', transform: `rotate(${Math.sin(f / 50) * 2}deg)`}}><Logo size={120} /></div>
		</AbsoluteFill>
	);
};

// ── 4. 챕터 (16:9, 3초). 제목이 없으면 번호만
export const BrandChapter = ({num = '01', title = ''}) => {
	const f = useCurrentFrame(); const t = T.chapter;
	const tt = interpolate(f, [t.title, t.title + 12], [0, 1], {...clamp, easing: ease});
	return (
		<Paper f={f}>
			<AbsoluteFill style={{transform: shake(f, [[t.num, 10]]), opacity: fadeOut(f, t.len)}}>
				<div style={{position: 'absolute', top: title ? 260 : 340, left: 0, right: 0, textAlign: 'center', fontFamily: ensureFont(BRAND.font), fontSize: 48, fontWeight: 800, letterSpacing: '0.3em', color: C.accent,
					opacity: interpolate(f, [2, 10], [0, 1], clamp)}}>CHAPTER</div>
				<Stamped f={f} at={t.num} opt={{from: 2.3, dur: 8, rot: -6}} style={{top: title ? 330 : 410, left: 0, right: 0, textAlign: 'center'}}>
					<span style={{fontSize: 230, fontWeight: 900, color: C.ink, fontFamily: ensureFont(BRAND.font), lineHeight: 1}}>{num}</span>
				</Stamped>
				{title ? (
					<div style={{position: 'absolute', top: 640, left: 120, right: 120, textAlign: 'center', fontSize: 76, fontWeight: 800, color: C.ink, fontFamily: ensureFont(BRAND.font),
						opacity: tt, transform: `translateY(${(1 - tt) * 30}px)`}}>{title}</div>
				) : null}
				<div style={{position: 'absolute', right: 70, bottom: 60, opacity: 0.9}}><Logo size={110} /></div>
			</AbsoluteFill>
		</Paper>
	);
};

// ── 5. 전환 (투명, 1초). T.stinger.cover 프레임에 화면을 다 덮는다 → 그 프레임에 컷을 맞춘다
export const BrandStinger = () => {
	const f = useCurrentFrame(); const t = T.stinger;
	const bars = [C.accent, C.ink, C.bg];
	return (
		<AbsoluteFill style={{overflow: 'hidden'}}>
			{bars.map((col, i) => {
				const a = t.inStart + i * 2, b = t.full - 4 + i * 2;
				const x = f < t.full ? interpolate(f, [a, b], [-130, 0], {...clamp, easing: ease}) : interpolate(f, [t.outStart + i * 2, t.outStart + 8 + i * 2], [0, 130], {...clamp, easing: Easing.in(Easing.cubic)});
				return <div key={i} style={{position: 'absolute', top: '-20%', height: '140%', left: '-20%', width: '140%', background: col, transform: `translateX(${x}%) skewX(-12deg)`}} />;
			})}
			<div style={{position: 'absolute', left: 0, right: 0, top: 0, bottom: 0, display: 'flex', alignItems: 'center', justifyContent: 'center',
				opacity: interpolate(f, [t.full - 2, t.full + 1, t.outStart, t.outStart + 3], [0, 1, 1, 0], clamp), transform: `scale(${stamp(f, t.full, {from: 1.7, dur: 4}).s})`}}><Logo size={260} /></div>
		</AbsoluteFill>
	);
};

// ── 6. 엔딩 (16:9, 12초). 점선 칸 2개 = 유튜브 최종 화면 동영상 자리
const SubBtn = ({f, at, scale = 1}) => {
	const pressed = f >= at;
	const k = pressed ? stamp(f, at, {from: 1.25, dur: 3}).s : 1;
	return (
		<div style={{display: 'inline-flex', alignItems: 'center', gap: 14 * scale, padding: `${18 * scale}px ${42 * scale}px`, borderRadius: 999, transform: `scale(${k})`,
			background: pressed ? '#8a8a8a' : '#E62117', color: '#fff', fontSize: 44 * scale, fontWeight: 900, fontFamily: ensureFont(BRAND.font), boxShadow: '0 10px 30px rgba(0,0,0,0.3)'}}>
			{pressed ? '구독중 ✓' : '구독'}
		</div>
	);
};
export const BrandEnding = ({headA = '다음 영상에서', headB = '또 만나요'}) => {
	const f = useCurrentFrame(); const t = T.ending;
	const h = interpolate(f, [t.head, t.head + 14], [0, 1], {...clamp, easing: ease});
	const slot = (x, d) => {
		const k = interpolate(f, [t.slots + d, t.slots + d + 14], [0, 1], {...clamp, easing: ease});
		return <div style={{position: 'absolute', left: x, top: 470, width: 660, height: 372, borderRadius: 18, border: `5px dashed ${C.ink}`, opacity: k * 0.55, transform: `scale(${0.9 + 0.1 * k})`}} />;
	};
	return (
		<Paper f={f}>
			<AbsoluteFill style={{transform: shake(f, [[t.logo, 10]])}}>
				<Stamped f={f} at={t.logo} opt={{from: 2.2, dur: 8, rot: -6}} style={{left: 110, top: 70}}><Logo size={210} /></Stamped>
				<div style={{position: 'absolute', left: 360, top: 105, fontFamily: ensureFont(BRAND.font), opacity: h, transform: `translateX(${(1 - h) * 40}px)`}}>
					<div style={{fontSize: 88, fontWeight: 900, color: C.ink}}>{headA} <span style={{color: C.accent}}>{headB}</span></div>
					<div style={{marginTop: 18}}><SubBtn f={f} at={t.press} /></div>
				</div>
				{slot(160, 0)}
				{slot(1100, 6)}
			</AbsoluteFill>
		</Paper>
	);
};

// ── 7. 쇼츠 인트로 (9:16, 2초) — 20초 넘는 쇼츠 맨 앞에만
export const BrandShortsIntro = () => {
	const f = useCurrentFrame(); const t = T.sh_intro;
	const cs = chars(BRAND.name);
	const size = fitSize(cs.length, 900, 170);
	return (
		<Paper f={f}>
			<AbsoluteFill style={{transform: shake(f, [[t.logo, 12]]), opacity: fadeOut(f, t.len, 6)}}>
				<Stamped f={f} at={t.logo} opt={{from: 2.4, dur: 8, rot: -8}} style={{left: 540 - 190, top: 520}}><Logo size={380} /></Stamped>
				<NameStamps f={f} at={t.name} step={t.step} size={size} top={1000} />
			</AbsoluteFill>
		</Paper>
	);
};

// ── 8. 쇼츠 아웃트로 (9:16, 4초) — 항상 맨 끝
export const BrandShortsOutro = ({headA = '구독하고', headB = '다음 영상도 같이 봐요'}) => {
	const f = useCurrentFrame(); const t = T.sh_outro;
	const a = interpolate(f, [t.head, t.head + 12], [0, 1], {...clamp, easing: ease});
	const b = interpolate(f, [t.head + 10, t.head + 22], [0, 1], {...clamp, easing: ease});
	return (
		<Paper f={f}>
			<AbsoluteFill style={{transform: shake(f, [[t.logo, 10]])}}>
				<Stamped f={f} at={t.logo} opt={{from: 2.2, dur: 8, rot: -6}} style={{left: 540 - 170, top: 360}}><Logo size={340} /></Stamped>
				<div style={{position: 'absolute', top: 820, left: 60, right: 60, textAlign: 'center', fontFamily: ensureFont(BRAND.font)}}>
					<div style={{fontSize: 92, fontWeight: 900, color: C.ink, opacity: a, transform: `translateY(${(1 - a) * 30}px)`}}>{headA}</div>
					<div style={{fontSize: 74, fontWeight: 900, color: C.accent, opacity: b, transform: `translateY(${(1 - b) * 30}px)`, marginTop: 10}}>{headB}</div>
					<div style={{marginTop: 70}}><SubBtn f={f} at={t.press} scale={1.3} /></div>
				</div>
			</AbsoluteFill>
		</Paper>
	);
};
