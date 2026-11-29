import React from 'react';
import {interpolate} from 'remotion';
import {ACCENT, CardShell, INK, MUTED, accentA, inkA, useStagger} from './Card';

// 쿠커(흰 선) 안으로 컵(노란 선)이 내려앉아 높이가 딱 맞는 그림
export const StackCard = ({data, bg}) => {
	const drop = useStagger(14);
	const label = useStagger(34);
	const cupY = interpolate(drop, [0, 1], [-70, 0]);
	return (
		<CardShell eyebrow={data.eyebrow} title={data.title} bg={bg}>
			<div style={{display: 'flex', alignItems: 'center', gap: 34}}>
				<svg width={230} height={210} viewBox="0 0 230 210">
					<rect x={20} y={40} width={190} height={160} rx={14} fill={inkA(8)} stroke={inkA(85)} strokeWidth={5} />
					<rect x={10} y={30} width={210} height={14} rx={7} fill={inkA(85)} opacity={0.5} />
					<g transform={`translate(0, ${cupY})`}>
						<rect x={55} y={52} width={120} height={146} rx={10} fill={accentA(15)} stroke={ACCENT} strokeWidth={5} />
					</g>
					<line x1={0} x2={230} y1={42} y2={42} stroke={ACCENT} strokeWidth={2} strokeDasharray="6 6" opacity={drop} />
				</svg>
				<div style={{opacity: Math.min(label * 2, 1)}}>
					<div style={{fontSize: 24, color: MUTED}}>{data.outer}</div>
					<div style={{fontSize: 30, fontWeight: 800, color: INK, margin: '4px 0 14px'}}>+ {data.inner}</div>
					<div style={{fontSize: 40, fontWeight: 800, color: ACCENT}}>{data.result}</div>
				</div>
			</div>
		</CardShell>
	);
};
