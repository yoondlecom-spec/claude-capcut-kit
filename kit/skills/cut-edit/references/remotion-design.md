# Remotion 그래픽 (정보 카드·챕터 영상) 과 채널 기본 디자인

## 준비
- 프로젝트: `~/remotion-cards`. 없으면 강의 키트 설치(`python ~/claude-capcut-kit/install/setup.py`)가 만든다 (Node: `~/.local/node`, 윈도우 `%USERPROFILE%\.local\node`. 없으면 `setup_env.py`가 nodejs.org 공식 LTS를 받아 체크섬 확인 후 설치).
- 외장하드(exFAT)에는 두지 않는다(npm 심볼릭 링크 불가).
- **(맥북) macOS 13**: Remotion 내장 인코더가 macOS 14 기능을 요구해 영상 렌더링이 실패한다. `scripts/render.py`가 PNG/JPEG 프레임 → 시스템 ffmpeg로 우회한다. 윈도우에서도 같은 방식으로 렌더링한다.
- 무거운 작업(Homebrew 빌드 등)이 동시에 돌면 시간 초과로 실패한다. `uptime` 부하를 먼저 본다.

## 영상마다 디자인을 새로 정한다 (2026-11-07 사용자 지적: "카드가 매번 같고 단조롭다")
- 원인: 아래 "채널 기본 디자인" 한 벌(색·위치·움직임 고정)을 모든 영상에 썼다.
- **이번 영상의 톤(캠핑 감성·가족·리뷰 정보형 등)에 맞춰 2~3안을 만든다:** 색(영상 대표 색을 화면에서 뽑기), 글꼴, 움직임(미끄러짐·튀어오름·타자·마스크 드러남 등), 위치·모양(패널·선·손글씨·종이 질감 등)을 안마다 다르게. 실제 장면 위 정지 화면으로 비교해 하나를 고르고 이유를 적는다.
- **분위기는 "테마"로 정한다(2026-11-17).** 색·글꼴·움직임을 `~/remotion-cards/themes/<이름>.json` 한 파일로 만들고 `render.py ... --theme <이름>`으로 렌더하면 카드가 그 분위기로 나온다(코드 수정 없음). 기본 제공: `campfire`(잔잔·따뜻·명조), `clean`(밝은 정보형), `punchy`(역동). **고정 디자인을 두지 않는다**: 영상마다 장면에서 색을 뽑아 테마를 새로 만들거나 고르고, 지난 영상과 같으면 이유를 적는다. 값 설명은 `src/theme.jsx` 맨 위, 모션 강도·묻는 규칙은 `references/remotion-motion.md`.
- `디자인.json`(작업 폴더): `{"<프로젝트 이름>": {"스타일": "이름", "테마": "punchy", "색": [...], "글꼴": "...", "움직임": "...", "모션": {"강도": "역동", "효과": ["단어 강조"], "이유": "..."}, "위치": "...", "이유": "...", "후보": ["정지화면1.png", "정지화면2.png"]}}`. 지난 영상(`profiles/*.json`의 design)과 같으면 "같은 디자인 이유"를 적는다. `compare_edit.py --profile-out`이 고른 디자인을 프로필에 남긴다. 출고 검사 16번이 확인한다.
- 한 영상 안에서도 종류를 섞는다(정보 카드·체크 목록·숫자 강조·장소 태그·로어서드·말풍선 등). 재료: `~/remotion-cards/src`의 틀 + 오픈소스 틀(`research/` — reactvideoeditor/remotion-templates, MIT).
- 가독성(대비·크기)은 지킨다. 아래 채널 기본 디자인은 "잘 보인다"고 확인된 안전한 한 안으로 후보에 넣어도 된다.

## 채널 기본 디자인 (사용자가 "잘 보인다"고 확인 — 후보 중 하나)
- 색: 패널 `rgba(14,16,20,0.80)`, 강조 노랑 `#FFC24A`, 보조 흰색 62%. 글꼴: Apple SD Gothic Neo 굵게(윈도우에서는 맑은 고딕으로 대신 그려짐 — `Card.jsx`의 `FONT`. 모양이 조금 달라지니 정지 화면으로 확인).
- **정보 카드** (`Card.jsx` 틀, 투명 .mov, 6~7초): 왼쪽 위 640px 카드, 노란 막대+작은 머리말+큰 제목, 들어올 때 옆에서 미끄러짐.
  - 종류: 막대 비교(CompareCard·ThicknessCard), 체크 목록(ListCard: ok/no/tip), 구성 그림(LineupCard), 그림+결과(StackCard).
  - **인물이 손에 든 소품을 가리면 `side: "right"`로 오른쪽에 둔다**(무게 비교, 자석 시연에서 필요했음). 정지 화면으로 확인.
  - 수치는 영상에서 말한 것만. 주관적 수치는 그렇다고 적는다("손으로 들어 본 느낌").
  - 같은 때 같은 내용을 보이던 정보 자막은 지운다(`overlays.py --remove-dup`).
- **챕터 영상** (`ChapterFull.jsx`, 2.5초, H.264+효과음): **위에 겹치지 않고 클립 사이에 끼워 넣는다.**
  배경 = 바로 다음 장면 정지 화면이 선명→흐리고 어둡게(0~0.3초) → 가운데 "CHAPTER / 큰 노란 번호 / 제목 / 노란 밑줄" → 다시 선명하게 돌아가 다음 클립으로 이어짐.
  - 효과음: `scripts/sfx.py`(휙+띵 합성, 저작권 없음).
  - 겹치는 방식(`ChapterCard.jsx`, 왼쪽 아래 띠)은 사용자가 원하지 않았다(참고용으로만 남김).

## 공식 Remotion 스킬 (2026-11-17 설치)
- `~/remotion-cards/.claude/skills/`에 remotion-dev/skills(공식)가 설치돼 있다(`npx remotion skills add`, 잠금 파일 `skills-lock.json`). 카드를 새로 만들거나 고칠 때 `remotion-markup`(애니메이션·타이밍·효과·폰트)을 먼저 읽는다. 스킬 버전은 4.0.544, 프로젝트는 4.0.540이라 새 API는 `node -e`로 있는지 확인하고 쓴다(`Easing.spring`·`Interactive`·`CanvasImage`는 있음).
- 적용 규칙: 시간은 `초 × fps`(`useVideoConfig`의 fps)로 계산 / `interpolate`는 기본 clamp(스프링이 넘치는 맛을 일부러 살릴 때만 extend + 주석) / 움직임은 `translate`·`scale`·`rotate` 개별 속성 + `interpolate`를 style에 인라인 / `useCurrentFrame`은 가장 작은 컴포넌트에서만.
- **고친 뒤에는 고치기 전 정지 화면과 픽셀 비교한다**(`render.py still` 전후 + PIL `ImageChops.difference`). 디자인을 바꾸려는 게 아니면 완전히 같아야 한다. 시범: `ListCard.jsx`(원본 `ListCard.jsx.bak_20261117`) — 3프레임 모두 동일.
- **글꼴은 테마의 `font` 값**: `noto`(Noto Sans KR, 기본·사용자 결정 2026-11-17) · `serif`(Noto Serif KR 명조) · `system`(예전 방식: Apple SD Gothic Neo → 시스템 기본) · 직접 쓴 CSS font-family. 로컬 파일(`public/fonts/*.ttf`)을 `@remotion/fonts`로 불러와 오프라인·Mac/Windows가 같은 모양이다(`src/fontpick.js`). 글꼴을 더 쓰려면 파일을 넣고 `LOCAL`에 한 줄 추가(라이선스 확인). 예전 영상과 맞출 때는 테마에 `"font": "system"`. ※ `REMOTION_FONT` 환경 변수는 없어졌다.
- **테마 구조(2026-11-17)**: `src/theme.jsx`(기본 테마·`withTheme`) → `index.jsx`가 모든 컴포지션을 감싸 CSS 변수로 내려보냄 → `Card.jsx`의 `ACCENT·INK·MUTED·BAD·PANEL·inkA()·accentA()·panelA()`가 그 변수를 읽음. 테마 없이 렌더해도 같은 기본값이 나온다(`var(--x, 기본값)`). 움직임(`motion`·`stagger`)은 `CardShell`·`useStagger`가 읽어서 **정보 카드 5종**(List·Compare·Thickness·Lineup·Stack)에 반영된다.
- **검증(2026-11-17)**: 기본 테마가 이전 렌더와 15개 컴포지션 중 14개 픽셀 동일, StackCard 한 곳만 윗테두리 띠(3×14px쯤)에서 색 값이 최대 2/255 다름(눈으로는 구분 불가). 시험 테마 3종은 색·모서리·글꼴·등장 속도가 실제로 달라졌고(카드 왼쪽 끝 x, 프레임8: 기본 1209 / campfire 1228 / punchy 1175), 명조도 적용 확인. 백업: `src.bak_20261117/`(옛 src 전체).
- **옮기지 않은 것**: `Vs·CampGuide·BodyFX·ShortsFX·ShortsCO·Yc·TalkGfx·Magazine·Byeol·MagChapter·ShortTitle` 등 `Card.jsx`를 쓰지 않는 파일(자체 색·글꼴)은 `--theme`을 줘도 안 바뀐다. 영상 위에 직접 얹히는 글자·어두운 그라디언트(챕터·장소 태그·사진쇼·표지·지도 배경)의 흰색·검정은 의도적으로 고정(밝은 테마에서도 읽혀야 함). `QCaption`은 index.jsx에 등록돼 있지 않아 렌더로 확인하지 못했다(문법만 확인).
- 글꼴과 무관하게 이미 있던 경고: Thickness·Lineup·Weight·Price 카드의 보조 설명 줄이 18~20px(짧은 변의 2% 미만)라 `card_qc.py`가 작은 글자로 경고한다. 크기를 올릴지는 사용자 결정. `clean` 테마(밝은 패널)는 일부 글자 줄이 대비 3.6:1(큰 글자 기준만 통과)이라 보조 글자 색을 더 진하게 할지 확인이 필요하다.
- 사용자 결정이 필요한 것(바꾸면 모양이 달라짐): `box-shadow`를 미리 만든 이미지로 대체(렌더 속도) / 큰 명조 글꼴 파일(약 24MB)이 렌더 때마다 번들에 복사되는 비용.

## 카드 검사 (렌더 직후, 프로젝트에 넣기 전)
- `python -X utf8 scripts/card_qc.py <카드_투명.mov 또는 정지 화면.png>` — 화면 가장자리 안전 여백(짧은 변의 3.5%), 글자 줄별 대비(4.5:1, 큰 글자 3.0:1), 글자 줄 높이(짧은 변의 2% 미만이면 작은 글자 경고)를 본다. 경고가 있으면 정지 화면에서 그 줄(y 좌표)을 눈으로 확인하고 고치거나 이유를 적는다.
- 픽셀만 보는 근사라 막대 그래프·아이콘이 섞이면 틀릴 수 있다. 경고가 없어도 정지 화면은 한 번 직접 본다.
- 기준 출처: digitalsamba/claude-code-video-toolkit(MIT) `qc.py --layout`. 같은 곳의 디자인 금칙(강조색 하나·제목 크기 5단계 이내·같은 타일 반복/글로우/그림자 지양)은 후보 디자인을 고를 때 참고만 한다 — 사용자가 확인한 채널 기본 디자인이 우선.
- 챕터 영상·효과음을 넣은 뒤에는 `scripts/sync_check.py <프로젝트>`로 소리와 화면이 0.1초 안에 맞는지 본다(의도해서 늦춘 효과음은 이유를 적고 넘어간다).

## 디자인을 고르는 단계
- 매번 정지 화면 2~3안을 만들어 내가 고르고(이유를 `디자인.json`에), 보고서에 후보 이미지를 붙인다. 사용자가 다른 안을 고르면 바꾼다. 넣지 않으려면 `출고결정.json`에 "그래픽 없음 이유".

## 렌더링 → 넣기 흐름
1. `cards.json`(영상마다 새로)·`index.jsx`의 CARDS 목록 작성
2. `python3 render.py still <Composition>Preview out.png` 로 실제 장면 위 정지 화면 확인(배경은 `public/bg_*.jpg`에 넣을 시점 장면 캡처)
3. `python3 render.py overlay <Composition>Card <work_dir>/remotion/<이름>Card_투명.mov`
4. `overlays.py`로 프로젝트에 추가(캡컷 종료 필요)
- 챕터: `chapters.py plan` → 장마다 `render.py full ChapterFull …/ChapterNN.mp4 --props '{"num":"NN","title":"…","bgName":"bg_chNN.jpg"}' --sfx … --seconds 2.5` → `chapters.py insert`
