import React from 'react';
import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {ACCENT, FONT, accentA} from './Card';

// 이동 경로 애니메이션(지도 타일 없이 GPS 좌표만으로 그림). 1단계 전체 경로 → 2단계 도착지 확대.
// props: title, stages [{label, points [{name, lat, lon, note}]}], 각 단계 프레임 수 stageFrames
const W = 1920, H = 1080;

function project(points, pad) {
	const lat0 = points.reduce((a, p) => a + p.lat, 0) / points.length;
	const k = Math.cos((lat0 * Math.PI) / 180);
	const xs = points.map((p) => p.lon * k), ys = points.map((p) => -p.lat);
	const [x0, x1, y0, y1] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
	const s = Math.min((W - 2 * pad) / Math.max(x1 - x0, 1e-6), (H - 2 * pad) / Math.max(y1 - y0, 1e-6));
	const ox = (W - (x1 - x0) * s) / 2, oy = (H - (y1 - y0) * s) / 2 + 40;
	return points.map((p, i) => ({...p, x: ox + (xs[i] - x0) * s, y: oy + (ys[i] - y0) * s}));
}

const Stage = ({stage, f, len}) => {
	const {fps} = useVideoConfig();
	const pts = project(stage.points, 260);
	const segs = pts.slice(1).map((p, i) => [pts[i], p]);
	const draw = interpolate(f, [12, len - 30], [0, segs.length], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
	const op = interpolate(f, [0, 8, len - 8, len], [0, 1, 1, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
	return (
		<AbsoluteFill style={{opacity: op}}>
			<svg width={W} height={H} style={{position: 'absolute'}}>
				{segs.map(([a, b], i) => {
					const t = Math.max(0, Math.min(1, draw - i));
					const len2 = Math.hypot(b.x - a.x, b.y - a.y);
					return (
						<g key={i}>
							<line x1={a.x} y1={a.y} x2={b.x} y2={b.y} stroke="rgba(255,255,255,0.12)" strokeWidth={6} strokeLinecap="round" />
							<line x1={a.x} y1={a.y} x2={b.x} y2={b.y} stroke={ACCENT} strokeWidth={7} strokeLinecap="round"
								strokeDasharray={len2} strokeDashoffset={len2 * (1 - t)} />
						</g>
					);
				})}
			</svg>
			{pts.map((p, i) => {
				const appear = spring({frame: f - 12 - (i === 0 ? 0 : ((len - 42) / segs.length) * i), fps, config: {damping: 14}});
				const last = i === pts.length - 1;
				return (
					<div key={p.name} style={{position: 'absolute', left: p.x, top: p.y, transform: 'translate(-50%, -50%)'}}>
						<div style={{width: last ? 34 : 24, height: last ? 34 : 24, borderRadius: '50%', background: last ? ACCENT : 'white',
							boxShadow: `0 0 0 ${8 * appear}px ${accentA(25)}`, transform: `scale(${appear})`}} />
						<div style={{position: 'absolute', left: p.side === 'left' ? 'auto' : 40, right: p.side === 'left' ? 40 : 'auto', top: -26,
							whiteSpace: 'nowrap', opacity: appear, textAlign: p.side === 'left' ? 'right' : 'left'}}>
							<div style={{fontSize: 40, fontWeight: 800, color: 'white', textShadow: '0 3px 14px rgba(0,0,0,0.7)'}}>{p.name}</div>
							{p.note && <div style={{fontSize: 26, fontWeight: 600, color: 'rgba(255,255,255,0.62)'}}>{p.note}</div>}
						</div>
					</div>
				);
			})}
			<div style={{position: 'absolute', left: 120, top: 90, display: 'flex', alignItems: 'center', gap: 14}}>
				<div style={{width: 10, height: 34, borderRadius: 5, background: ACCENT}} />
				<div style={{fontSize: 32, fontWeight: 700, color: ACCENT}}>{stage.label}</div>
			</div>
		</AbsoluteFill>
	);
};

export const RouteMap = ({title, stages, stageFrames = 120}) => {
	const f = useCurrentFrame();
	return (
		<AbsoluteFill style={{fontFamily: FONT, background: 'radial-gradient(ellipse at 50% 40%, #1d2a38 0%, #0b0f14 75%)'}}>
			<AbsoluteFill style={{backgroundImage: 'linear-gradient(rgba(255,255,255,0.035) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,0.035) 1px, transparent 1px)',
				backgroundSize: '80px 80px'}} />
			{stages.map((s, i) => {
				const lf = f - i * stageFrames;
				return lf >= 0 && lf < stageFrames ? <Stage key={i} stage={s} f={lf} len={stageFrames} /> : null;
			})}
			{title && <div style={{position: 'absolute', left: 120, top: 136, fontSize: 64, fontWeight: 800, color: 'white'}}>{title}</div>}
		</AbsoluteFill>
	);
};
