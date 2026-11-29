import React from 'react';
import {Composition as RemotionComposition, registerRoot} from 'remotion';
import {withTheme} from './theme';
import cards from './cards.json';  // 영상마다 새로 작성 (예시: cards.example.json)
import {ChapterCard} from './ChapterCard';
import {ChapterFull} from './ChapterFull';
import {CompareCard} from './CompareCard';
import {LineupCard} from './LineupCard';
import {ListCard} from './ListCard';
import {StackCard} from './StackCard';
import {ThicknessCard} from './ThicknessCard';
import {RouteMap} from './RouteMap';
import {PlaceTag} from './PlaceTag';
import {AdTag} from './AdTag';
import {MagChapter} from './MagChapter';
import {Cover} from './Cover';
import {QCaption} from './QCaption';
import {ShortTitle, EndTag, CtaCard} from './ShortTitle';
import {BrandIntro, BrandNameTag, BrandBug, BrandChapter, BrandStinger, BrandEnding, BrandShortsIntro, BrandShortsOutro} from './BrandStarter';
import BT from './brand_timing.json';
// 사진 슬라이드쇼(PhotoShow.jsx)는 영상마다 사진 목록을 넣어 여기에 등록해서 쓴다.

// 모든 컴포지션을 테마(theme.jsx)로 감싼다: 테마는 props.theme 또는 환경 변수 REMOTION_THEME로 준다.
const themed = new WeakMap();
const Composition = (p) => {
	if (!themed.has(p.component)) themed.set(p.component, withTheme(p.component));
	return <RemotionComposition {...p} component={themed.get(p.component)} />;
};
const HD = {fps: 30, width: 1920, height: 1080};
const VERT = {fps: 30, width: 1080, height: 1920};

// 정보 카드: [이름, 컴포넌트, cards.json 키, 길이(프레임)] — 투명 배경 본 렌더링용
const CARDS = [
	['Thickness', ThicknessCard, 'thickness', 210],
	['Lineup', LineupCard, 'lineup', 180],
	['Weight', CompareCard, 'weight', 180],
	['Price', CompareCard, 'price', 210],
	['Magnet', ListCard, 'magnet', 210],
	['Stacking', StackCard, 'stacking', 180],
];

const Root = () => (
	<>
		{/* ── 브랜드 세트 기본판 (brand.json) ── */}
		<Composition id="BrandIntro" component={BrandIntro} durationInFrames={BT.intro.len} {...HD} />
		<Composition id="BrandNameTag" component={BrandNameTag} durationInFrames={BT.nametag.len} {...HD} defaultProps={{line: ''}} />
		<Composition id="BrandBug" component={BrandBug} durationInFrames={BT.bug.len} {...HD} />
		<Composition id="BrandChapter" component={BrandChapter} durationInFrames={BT.chapter.len} {...HD} defaultProps={{num: '01', title: ''}} />
		<Composition id="BrandStinger" component={BrandStinger} durationInFrames={BT.stinger.len} {...HD} />
		<Composition id="BrandEnding" component={BrandEnding} durationInFrames={BT.ending.len} {...HD} defaultProps={{headA: '다음 영상에서', headB: '또 만나요'}} />
		<Composition id="BrandShortsIntro" component={BrandShortsIntro} durationInFrames={BT.sh_intro.len} {...VERT} />
		<Composition id="BrandShortsOutro" component={BrandShortsOutro} durationInFrames={BT.sh_outro.len} {...VERT} defaultProps={{headA: '구독하고', headB: '다음 영상도 같이 봐요'}} />

		{/* ── 챕터·표기·태그 (props로 글자를 넣는다) ── */}
		<Composition id="Chapter" component={ChapterCard} durationInFrames={90} {...HD} defaultProps={{num: '01', title: '챕터 제목'}} />
		<Composition id="ChapterFull" component={ChapterFull} durationInFrames={75} {...HD} defaultProps={{num: '01', title: '챕터 제목'}} />
		<Composition id="MagChapter" component={MagChapter} durationInFrames={105} {...HD} defaultProps={{n: '01', total: 5, title: '챕터 제목', icon: 'home'}} />
		<Composition id="AdTag" component={AdTag} durationInFrames={150} {...HD} defaultProps={{label: '유료 광고 포함', sub: ''}} />
		<Composition id="PlaceTag" component={PlaceTag} durationInFrames={105} {...HD} defaultProps={{day: 'DAY 1', place: '장소 이름', sub: ''}} />
		<Composition id="QCaption" component={QCaption} durationInFrames={120} {...HD} defaultProps={{q: '질문을 적어 주세요', n: 1}} />
		<Composition id="InfoList" component={ListCard} durationInFrames={240} {...HD} defaultProps={{data: cards.magnet}} />
		<Composition id="RouteMap" component={RouteMap} durationInFrames={150} {...HD}
			defaultProps={{stageFrames: 150, stages: [{label: '예시 경로', points: [{name: '서울', lat: 37.5665, lon: 126.978, note: '출발'}, {name: '강릉', lat: 37.7519, lon: 128.8761, note: '도착'}]}]}} />
		<Composition id="Cover" component={Cover} durationInFrames={1} {...HD} defaultProps={{title: '영상 제목', tag: '', sub: '', bgName: ''}} />

		{/* ── 쇼츠 글자 (9:16) ── */}
		<Composition id="ShortTitle" component={ShortTitle} durationInFrames={96} {...VERT} defaultProps={{lines: ['제목'], hi: 0, top: 330, size: 112}} />
		<Composition id="ShortCta" component={CtaCard} durationInFrames={78} {...VERT} defaultProps={{reason: '전체 영상은\n채널에서', action: '구독하고 다음 영상도 같이 봐요'}} />
		<Composition id="ShortEndTag" component={EndTag} durationInFrames={60} {...VERT} defaultProps={{text: '내 채널'}} />

		{/* ── 정보 카드 (cards.json) ── */}
		{CARDS.map(([name, Comp, key, frames]) => (
			<Composition key={name} id={`${name}Card`} component={Comp} durationInFrames={frames} {...HD} defaultProps={{data: cards[key]}} />
		))}
	</>
);

registerRoot(Root);
