import React from 'react';
import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';

// 숏폼 첫 제목(1080x1920, 투명 배경). 예능 자막형: 줄마다 튕기며 떨어지고, 강조 줄에 형광 마커가 쓸고 지나간다.
// 위쪽 안전영역(상단 15%) 아래 y=330 부근에서 시작한다. props: lines(문자열 배열), hi(강조할 줄 번호), top
const FONT = '"Noto Sans KR", "Malgun Gothic", sans-serif';
const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'};

export const ShortTitle = ({lines = ['제목'], hi = -1, top = 330, size = 132, variant = 'pop'}) => {
	if (variant === 'label') return <LabelTitle lines={lines} top={top} />;
	const f = useCurrentFrame();
	const {fps, durationInFrames: N} = useVideoConfig();
	const exit = interpolate(f, [N - 12, N], [1, 0], clamp);
	const exitY = interpolate(f, [N - 12, N], [0, -60], clamp);
	const breathe = 1 + 0.012 * Math.sin(f / 5);
	return (
		<AbsoluteFill style={{fontFamily: FONT, opacity: exit}}>
			<div style={{position: 'absolute', left: 0, right: 0, top, textAlign: 'center', transform: `translateY(${exitY}px) rotate(-3deg) scale(${breathe})`, transformOrigin: 'center'}}>
				{lines.map((ln, i) => {
					const s = spring({frame: f - i * 5, fps, config: {damping: 8, mass: 0.6, stiffness: 140}});
					const mark = interpolate(f, [i * 5 + 10, i * 5 + 24], [0, 100], clamp);
					const isHi = i === hi;
					return (
						<div key={i} style={{position: 'relative', display: 'block', lineHeight: 1.12, margin: '2px 0', transform: `translateY(${(1 - s) * -420}px) scale(${0.55 + 0.45 * s}) rotate(${(1 - s) * (i % 2 ? 10 : -10)}deg)`, opacity: Math.min(1, s * 2.2)}}>
							{isHi ? <div style={{position: 'absolute', left: '50%', top: '58%', width: ln.length * size * 0.96, height: size * 0.34, marginLeft: -(ln.length * size * 0.96) / 2, background: '#FF4F81', borderRadius: 10, clipPath: `inset(0 ${100 - mark}% 0 0)`, transform: 'skewX(-12deg)'}} /> : null}
							<span style={{position: 'relative', fontSize: size, fontWeight: 900, letterSpacing: -4, color: isHi ? '#FFE14A' : '#FFFFFF', WebkitTextStroke: '14px #14110F', paintOrder: 'stroke fill', textShadow: '0 10px 0 #14110F, 0 14px 26px rgba(0,0,0,0.55)'}}>{ln}</span>
						</div>
					);
				})}
			</div>
		</AbsoluteFill>
	);
};

// 비교용 B안: 흰 라벨 판에 검정 글씨가 미끄러져 들어온다(많이 가림)
const LabelTitle = ({lines, top}) => {
	const f = useCurrentFrame(); const {fps, durationInFrames: N} = useVideoConfig();
	const s = spring({frame: f, fps, config: {damping: 14}}); const exit = interpolate(f, [N - 10, N], [1, 0], clamp);
	return (
		<AbsoluteFill style={{fontFamily: FONT, opacity: exit}}>
			<div style={{position: 'absolute', left: 60, right: 60, top, transform: `translateX(${(1 - s) * -900}px)`}}>
				<div style={{background: '#FFFFFF', borderRadius: 28, padding: '26px 40px', border: '6px solid #14110F', boxShadow: '12px 12px 0 #14110F'}}>
					{lines.map((ln, i) => <div key={i} style={{fontSize: 88, fontWeight: 900, color: '#14110F', lineHeight: 1.15, letterSpacing: -2}}>{ln}</div>)}
				</div>
			</div>
		</AbsoluteFill>
	);
};

// 마지막 2초: 채널 이름 알약이 튕기며 나타나고 별 하나가 반짝인다(구독 유도 문구는 넣지 않는다)
export const EndTag = ({text = '내 채널', top = 330}) => {
	const f = useCurrentFrame(); const {fps, durationInFrames: N} = useVideoConfig();
	const s = spring({frame: f, fps, config: {damping: 9, mass: 0.6}}); const exit = interpolate(f, [N - 8, N], [1, 0], clamp);
	const tw = interpolate(f, [8, 20, 34], [0, 1, 0.55], clamp);
	return (
		<AbsoluteFill style={{fontFamily: FONT, opacity: exit}}>
			<div style={{position: 'absolute', left: 0, right: 0, top, textAlign: 'center', transform: `scale(${0.4 + 0.6 * s}) rotate(${(1 - s) * -8 - 2}deg)`, opacity: Math.min(1, s * 2)}}>
				<div style={{display: 'inline-flex', alignItems: 'center', gap: 18, background: '#FFE14A', border: '6px solid #14110F', borderRadius: 60, padding: '18px 46px', boxShadow: '10px 10px 0 #14110F'}}>
					<svg width={64} height={64} viewBox="-30 -30 60 60" style={{overflow: 'visible', transform: `scale(${0.7 + 0.5 * tw}) rotate(${f * 4}deg)`}}>
						<path d="M0 -26 L7 -7 L26 0 L7 7 L0 26 L-7 7 L-26 0 L-7 -7 Z" fill="#14110F" />
					</svg>
					<span style={{fontSize: 84, fontWeight: 900, color: '#14110F', letterSpacing: -2}}>{text}</span>
				</div>
			</div>
		</AbsoluteFill>
	);
};

// 마지막 2.6초 CTA 카드: 위쪽에 "왜 더 봐야 하는지"(reason) 한 줄, 아래에 행동(action) 알약. 둘 다 튕기며 등장한다.
export const CtaCard = ({reason = '전체 이야기는 채널에서', action = '구독하고 다음 캠핑도 같이 가요', top = 360}) => {
	const f = useCurrentFrame(); const {fps, durationInFrames: N} = useVideoConfig();
	const s1 = spring({frame: f, fps, config: {damping: 9, mass: 0.6}}); const s2 = spring({frame: f - 9, fps, config: {damping: 9, mass: 0.6}});
	const exit = interpolate(f, [N - 8, N], [1, 0], clamp);
	const pulse = 1 + 0.035 * Math.sin(f / 3.2);
	return (
		<AbsoluteFill style={{fontFamily: FONT, opacity: exit}}>
			<div style={{position: 'absolute', left: 40, right: 40, top, textAlign: 'center'}}>
				<div style={{display: 'inline-block', transform: `scale(${0.4 + 0.6 * s1}) rotate(-2deg)`, opacity: Math.min(1, s1 * 2), fontSize: 100, whiteSpace: 'pre-line', fontWeight: 900, lineHeight: 1.18, color: '#FFFFFF', WebkitTextStroke: '14px #14110F', paintOrder: 'stroke fill', textShadow: '0 10px 0 #14110F, 0 14px 26px rgba(0,0,0,0.55)'}}>{reason}</div>
				<div style={{marginTop: 34}}>
					<div style={{display: 'inline-flex', alignItems: 'center', gap: 16, background: '#FFE14A', border: '6px solid #14110F', borderRadius: 60, padding: '16px 44px', boxShadow: '10px 10px 0 #14110F', transform: `scale(${(0.4 + 0.6 * s2) * pulse}) rotate(1.5deg)`, opacity: Math.min(1, s2 * 2)}}>
						<span style={{fontSize: 56, fontWeight: 900, color: '#14110F', letterSpacing: -1}}>{action}</span>
					</div>
				</div>
			</div>
		</AbsoluteFill>
	);
};
