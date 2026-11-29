import React from 'react';
import {interpolate} from 'remotion';
import {ACCENT, CardShell, INK, MUTED, inkA, useStagger} from './Card';

// 단순화한 컵 그림 (크기는 scale, 손잡이·뚜껑·이중벽 여부 표시)
const Cup = ({cup, highlight}) => {
	const h = 150 * cup.scale, w = 110 * cup.scale;
	const stroke = highlight ? ACCENT : inkA(85);
	return (
		<svg width={170} height={175} viewBox="0 0 170 175">
			<g transform={`translate(${(170 - w) / 2 - (cup.handle ? 10 : 0)}, ${170 - h})`}>
				{cup.lid ? <rect x={-6} y={-12} width={w + 12} height={10} rx={5} fill={stroke} opacity={0.9} /> : null}
				<path d={`M0 0 L${w} 0 L${w - 6} ${h} L6 ${h} Z`} fill={inkA(10)} stroke={stroke} strokeWidth={5} strokeLinejoin="round" />
				{cup.double ? <path d={`M10 6 L${w - 10} 6 L${w - 14} ${h - 8} L14 ${h - 8} Z`} fill="none" stroke={stroke} strokeWidth={2.5} opacity={0.7} /> : null}
				{cup.handle ? <path d={`M${w - 2} ${h * 0.22} C ${w + 34} ${h * 0.22}, ${w + 34} ${h * 0.7}, ${w - 4} ${h * 0.7}`} fill="none" stroke={stroke} strokeWidth={6} strokeLinecap="round" /> : null}
			</g>
		</svg>
	);
};

const Item = ({cup, delay, last}) => {
	const p = useStagger(delay);
	return (
		<div style={{width: 180, textAlign: 'center', opacity: Math.min(p * 2, 1), transform: `translateY(${interpolate(p, [0, 1], [24, 0])}px)`}}>
			<Cup cup={cup} highlight={last} />
			<div style={{fontSize: 27, fontWeight: 800, marginTop: 10, color: last ? ACCENT : INK}}>{cup.name}</div>
			<div style={{fontSize: 21, color: MUTED, marginTop: 4, lineHeight: 1.3, whiteSpace: 'pre-line', minHeight: 56}}>{cup.detail}</div>
		</div>
	);
};

export const LineupCard = ({data, bg}) => (
	<CardShell eyebrow={data.eyebrow} title={data.title} width={640} bg={bg}>
		<div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end'}}>
			{data.cups.map((cup, i) => <Item key={cup.name} cup={cup} delay={12 + i * 12} last={i === data.cups.length - 1} />)}
		</div>
	</CardShell>
);
