---
name: brand-set
description: 내 유튜브 채널 로고·이름으로 영상에 넣을 브랜드 세트(인트로·이름표·구석 로고·챕터·전환·엔딩·쇼츠 인트로/아웃트로)를 Remotion으로 만든다. 사용자가 "브랜드 세트 만들어줘", "내 로고로 인트로 만들어줘", "채널 인트로·엔딩 만들어줘", "로고 애니메이션 만들어줘", "브랜드 세트 하나 더 만들어줘", "세트 색 바꿔줘"라고 하거나 로고 그림을 주며 채널 그래픽을 부탁할 때 쓴다. 만든 세트를 본편·쇼츠에 넣는 일은 cut-edit가 references/brand-set.md 규칙으로 한다.
---

# 브랜드 세트 만들기
사용자에게 보이는 글은 한글. 사용자는 초보자다 — 파일 경로·명령어를 시키지 말고 내가 한다. 묻는 것은 `AskUserQuestion` 한 번에 모은다.
Remotion 프로젝트: `~/remotion-cards`(강의 키트 설치로 생김). 렌더: `python ~/.claude/skills/cut-edit/scripts/render.py`(full = mp4+효과음, overlay = 투명 .mov, still = PNG).

## 0. 받을 것 (한 번에 묻기)
- **로고 그림**: 파일을 채팅에 올리거나 위치를 알려 달라고 한다. 없으면 "첫 글자 동그라미"로 시작할 수 있다고 안내.
- **채널 이름**(화면에 크게 찍힐 글자), **한 줄 소개**(슬로건, 없어도 됨).
- **분위기**: 밝은 종이 / 어두운 밤 / 깔끔한 흰색 / 로고 색에서 뽑기(추천).
- **어느 쪽으로 만들지**: ① 기본판(10분 안팎, 도장 스타일, 바로 쓰기 — 추천) ② 공들인 세트(구성안 3개 → 고르기 → 제작, 1~2시간).
로고 그림 속 글자·사람 얼굴은 사용자 것인지 확인한다(다른 회사 로고·캐릭터로 만들어 달라면 만들지 않는다).

## 1. 로고 준비
1. 그림을 `~/remotion-cards/public/brand/<세트이름>/logo_src.png`로 복사(원본은 그대로).
2. 배경이 투명하지 않으면 `python scripts/prep_logo.py <원본> <출력.png>`로 배경을 지운다(가장자리 색을 배경으로 보고 지움, 원형 로고면 `--circle`). 결과 PNG를 열어 직접 확인하고, 글자가 깨졌으면 원본 그대로 쓴다.
3. 색 뽑기: `python scripts/prep_logo.py <로고> --colors` → 진한색·강조색·밝은색 후보. 분위기에 맞춰 `bg`·`ink`·`accent`를 정한다. **글자(ink)와 바탕(bg)의 명도 대비가 충분한지** 확인(어두운 바탕엔 밝은 글자).

## 2-A. 기본판 (도장 스타일)
1. `~/remotion-cards/src/brand.json`을 쓴다(형식: `src/brand.example.json`). 세트가 이미 있으면 덮어쓰기 전에 `src/brand_<옛이름>.json`으로 보관.
2. 효과음: `python ~/remotion-cards/audio/brand_sfx.py`.
3. 렌더 (`out/브랜드세트_<이름>/`, 파일 이름은 `cut-edit/references/brand-set.md` 표대로):
   - full: BrandIntro 5초, BrandChapter(번호 01~05, 제목 없음) 3초씩, BrandEnding 12초, BrandShortsIntro 2초, BrandShortsOutro 4초 — 각각 `--sfx audio/<이름>.wav`
   - overlay: BrandNameTag, BrandBug, BrandStinger (+ 같은 이름 wav를 `_효과음.wav`로 복사)
4. 점검 2회(아래 3절) → `사용법.md`(파일·길이·넣는 곳 표) 작성 → `~/remotion-cards/brand-sets.json`에 세트 추가.

## 2-B. 공들인 세트
`~/.claude/skills/cut-edit/references/video-brief.md`의 순서를 따른다: 구성안 3개(이름·분위기·움직임·효과음 한 줄씩, 정지 화면 미리보기 1장씩) → 사용자가 고름 → `src/Brand<이름>.jsx`로 새로 만든다(BrandStarter.jsx를 출발점으로 복사해 고친다. 시각은 JSON 하나로 모아 효과음 스크립트와 같이 쓴다) → 점검 2회. 그래픽 기법은 도구함 `~/.claude/skill-library/remotion/`·`motion/`의 SKILL.md를 참고한다.
- 캐릭터·배경 그림을 새로 그려야 하면 비용·계정이 드는 이미지 생성 도구를 쓸지 먼저 묻는다(묻지 않고 쓰지 않는다).
- 나레이션은 넣지 않는 것이 기본. 사용자가 원하면 문구 초안 → 승인 → 사용자의 음성 서비스 키(사용자가 직접 저장)로 만든다.

## 3. 점검 2회 (넘기기 전 반드시)
1. **화면**: 각 영상에서 프레임 6장씩 뽑아 한 장 격자로 보고 — 글자 잘림, 로고 찌그러짐, 대비, 빈 화면 순간, 9:16 안전 영역(위아래 250px)을 본다.
2. **소리·시각**: 효과음이 찍히는 프레임과 맞는지(±2프레임), 소리 크기(-16~-12 LUFS), 전환이 화면을 다 덮는 프레임(투명도 0인 픽셀 비율)을 재서 `사용법.md`에 "컷 지점" 프레임을 적는다.
문제를 고치고 다시 1·2를 돈다. 결과 격자 이미지를 사용자에게 보여 준다.

## 4. 끝나면
- 사용자에게: 만든 파일 목록, 대표 영상 1~2개, "다음부터 '컷편집 해줘' 하면 이 세트가 자동으로 들어간다", 세트가 2개 이상이면 영상마다 고르게 된다는 안내.
- `python ~/.claude/skills/cut-edit/scripts/save_backup.py -m "브랜드 세트 <이름>"`로 저장.
