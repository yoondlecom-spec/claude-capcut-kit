// 글꼴 등록부. 테마의 font 값(noto | serif | system | 직접 쓴 CSS font-family)을 실제 글꼴 목록으로 바꾸고,
// 로컬 글꼴 파일(public/fonts)은 처음 쓸 때 한 번만 불러온다(렌더는 불러오기가 끝날 때까지 기다린다).
//   noto   : Noto Sans KR (고딕, 기본)          — public/fonts/NotoSansKR-VF.ttf
//   serif  : Noto Serif KR (명조, 감성·에세이용)  — public/fonts/NotoSerifKR-VF.ttf
//   system : 예전 방식(Apple SD Gothic Neo → 시스템 기본)
// 글꼴을 더 쓰려면 public/fonts에 .ttf/.woff2를 넣고 LOCAL에 한 줄 추가한다(라이선스 OFL 등 확인).
import {continueRender, delayRender, staticFile} from 'remotion';
import {loadFont as loadLocal} from '@remotion/fonts';

const SYSTEM = '"Apple SD Gothic Neo", "AppleSDGothicNeo-Regular", sans-serif';
const LOCAL = {
	noto: {family: 'NotoSansKRLocal', file: 'fonts/NotoSansKR-VF.ttf'},
	serif: {family: 'NotoSerifKRLocal', file: 'fonts/NotoSerifKR-VF.ttf'},
	pen: {family: 'NanumPenLocal', file: 'fonts/NanumPenScript-Regular.ttf', weight: '400'},  // 나눔손글씨 펜(OFL, public/fonts/NanumPenScript-OFL.txt)
};
const started = {};

export const ensureFont = (key) => {
	const k = key || 'noto';
	if (k === 'system') return SYSTEM;
	const f = LOCAL[k];
	if (!f) return k;  // 이름이 아니라 CSS font-family 문자열을 직접 준 경우
	if (!started[k]) {
		started[k] = true;
		const h = delayRender(`글꼴 ${f.family}`);
		loadLocal({family: f.family, url: staticFile(f.file), weight: f.weight || '100 900'}).then(() => continueRender(h));
	}
	return `${f.family}, ${SYSTEM}`;
};

ensureFont('noto');  // 기본 글꼴은 항상 준비
