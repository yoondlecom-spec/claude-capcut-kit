import React from 'react';
import {interpolate} from 'remotion';
import {ACCENT, CardShell, INK, MUTED, inkA, useStagger} from './Card';

// 막대 비교 카드: 숫자 대신 display 문구를 보여 준다 (예: "30만 원+", "+40%")
const Row = ({row, max, delay}) => {
	const p = useStagger(delay);
	return (
		<div style={{marginBottom: 22, opacity: Math.min(p * 2, 1)}}>
			<div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', marginBottom: 10}}>
				<div style={{fontSize: 28, fontWeight: 600, color: row.accent ? INK : MUTED}}>{row.label}</div>
				<div style={{fontSize: 40, fontWeight: 800, color: row.accent ? ACCENT : INK}}>{row.display}</div>
			</div>
			<div style={{height: 18, borderRadius: 9, background: inkA(10), overflow: 'hidden'}}>
				<div style={{height: '100%', borderRadius: 9, width: `${interpolate(p, [0, 1], [0, (row.value / max) * 100])}%`,
					background: row.accent ? ACCENT : inkA(55)}} />
			</div>
		</div>
	);
};

export const CompareCard = ({data, bg}) => {
	const max = Math.max(...data.rows.map((r) => r.value));
	const foot = useStagger(40);
	return (
		<CardShell eyebrow={data.eyebrow} title={data.title} bg={bg} side={data.side}>
			{data.rows.map((row, i) => <Row key={row.label} row={row} max={max} delay={10 + i * 14} />)}
			{data.footnote ? <div style={{fontSize: 24, color: MUTED, marginTop: 6, opacity: Math.min(foot, 1)}}>{data.footnote}</div> : null}
		</CardShell>
	);
};
