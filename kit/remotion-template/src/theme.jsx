import React, {createContext, useContext} from 'react';
import {ensureFont} from './fontpick';

// 영상 분위기(테마). 값 하나로 색·글꼴·움직임을 바꾼다. 기본값 = 지금까지 쓰던 채널 기본 디자인.
// 쓰는 법: 렌더할 때 `render.py ... --theme themes/campfire.json`(또는 props의 theme) → withTheme이 CSS 변수로 내려보낸다.
// 우선순위: props.theme > 환경 변수 REMOTION_THEME(JSON) > 기본값.
export const DEFAULT_THEME = {
	font: 'noto',                   // noto | serif | system | CSS font-family 문자열
	accent: '#FFC24A',              // 강조색(막대·숫자·체크)
	ink: 'white',                   // 글자·선 기본색. 밝은 패널이면 어두운 색으로
	onAccent: 'white',              // 강조색 바탕 위 글자색
	panelBase: 'rgb(14,16,20)',     // 카드 패널 바탕색
	panelAlpha: 80,                 // 패널 불투명도(%)
	bad: '#FF6B5E',                 // 경고·X 표시색
	radius: 22,                     // 카드 모서리(px)
	shadow: '0 18px 50px rgba(0,0,0,0.35)',
	motion: {damping: 200, slide: 60, enterFrames: 18, exitFrames: 12},   // 카드 등장: 부드러움·미끄러지는 거리(px)·등장/퇴장 프레임
	stagger: {damping: 18, stiffness: 120},                               // 항목이 차례로 뜨는 스프링(작은 damping = 통통 튐)
};

const merge = (a, b = {}) => ({...a, ...b, motion: {...a.motion, ...(b.motion || {})}, stagger: {...a.stagger, ...(b.stagger || {})}});

let ENV_THEME = {};
try {
	if (process.env.REMOTION_THEME) ENV_THEME = JSON.parse(process.env.REMOTION_THEME);
} catch (e) {
	console.warn('REMOTION_THEME을 읽지 못해 기본 테마를 쓴다:', e.message);
}

export const resolveTheme = (over) => merge(merge(DEFAULT_THEME, ENV_THEME), over || {});

export const ThemeCtx = createContext(DEFAULT_THEME);
export const useTheme = () => useContext(ThemeCtx);

export const themeVars = (t) => ({
	'--font': ensureFont(t.font),
	'--accent': t.accent,
	'--ink': t.ink,
	'--on-accent': t.onAccent,
	'--panel-base': t.panelBase,
	'--panel-a': `${t.panelAlpha}%`,
	'--bad': t.bad,
	'--radius': `${t.radius}px`,
	'--shadow': t.shadow,
});

// 컴포지션 하나를 테마로 감싼다. display: contents라 화면 배치에는 영향이 없고 CSS 변수만 아래로 내려간다.
export const withTheme = (Comp) => {
	const Themed = (props) => {
		const t = resolveTheme(props.theme);
		return (
			<ThemeCtx.Provider value={t}>
				<div style={{display: 'contents', ...themeVars(t)}}>
					<Comp {...props} />
				</div>
			</ThemeCtx.Provider>
		);
	};
	Themed.displayName = `Themed(${Comp.displayName || Comp.name || 'Comp'})`;
	return Themed;
};
