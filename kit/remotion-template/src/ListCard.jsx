import React from 'react';
import {interpolate, useVideoConfig} from 'remotion';
import {ACCENT, BAD, CardShell, INK, MUTED, inkA, useStagger} from './Card';

// 항목 앞 표시: ok(강조색 체크), no(경고색 X), tip(글자색 점)
const Mark = ({kind}) => {
	const color = kind === 'ok' ? ACCENT : kind === 'no' ? BAD : inkA(80);
	return (
		<svg width={40} height={40} viewBox="0 0 40 40" style={{flexShrink: 0}}>
			<circle cx={20} cy={20} r={18} fill="none" stroke={color} strokeWidth={3.5} />
			{kind === 'ok' ? <path d="M11 20.5 L17.5 27 L29 14" fill="none" stroke={color} strokeWidth={4} strokeLinecap="round" strokeLinejoin="round" /> : null}
			{kind === 'no' ? <path d="M13 13 L27 27 M27 13 L13 27" stroke={color} strokeWidth={4} strokeLinecap="round" /> : null}
			{kind === 'tip' ? <circle cx={20} cy={20} r={5} fill={color} /> : null}
		</svg>
	);
};

// delay는 프레임 수. 호출하는 쪽에서 "초 × fps"로 계산해 넘긴다(fps가 바뀌어도 타이밍이 같게).
export const Item = ({item, delay}) => {
	const p = useStagger(delay);
	return (
		<div style={{display: 'flex', alignItems: 'center', gap: 18, marginBottom: 18,
			opacity: Math.min(p * 2, 1),
			// 스프링이 살짝 넘쳤다 돌아오는 움직임이 이 카드의 맛이라 clamp하지 않는다(extend 유지)
			translate: interpolate(p, [0, 1], ['-20px 0px', '0px 0px'], {extrapolateLeft: 'extend', extrapolateRight: 'extend'})}}>
			<Mark kind={item.kind} />
			<div>
				<div style={{fontSize: 30, fontWeight: 800, color: item.kind === 'no' ? BAD : INK}}>{item.label}</div>
				{item.detail ? <div style={{fontSize: 22, color: MUTED, marginTop: 2}}>{item.detail}</div> : null}
			</div>
		</div>
	);
};

// 첫 항목은 1/3초 뒤, 이후 항목은 0.4초 간격으로 등장 (30fps에서 예전 10프레임 + 12프레임 간격과 같다)
export const ListCard = ({data, bg}) => {
	const {fps} = useVideoConfig();
	return (
		<CardShell eyebrow={data.eyebrow} title={data.title} bg={bg} side={data.side}>
			{data.items.map((item, i) => <Item key={item.label} item={item} delay={Math.round((1 / 3 + i * 0.4) * fps)} />)}
		</CardShell>
	);
};
