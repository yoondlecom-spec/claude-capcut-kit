# 도구함 — 강의 키트가 설치한 도구를 쓰는 곳

원칙: **사용자는 도구 이름을 몰라도 된다.** "컷편집 해줘", "최종 검수해줘", "참고 영상 봐줘", "브랜드 세트 만들어줘" 네 마디로 시키고, 도구는 내가 단계에 맞춰 꺼낸다.
- 외부 스킬은 자동으로 끼어들지 않게 `~/.claude/skill-library/`(도구함)에 있다. 쓸 때는 해당 `SKILL.md`를 **직접 Read로 열어** 그 단계에서만 따른다. 우리 규칙(학습기록·안전 규칙·자막 규칙·브랜드 세트)이 언제나 우선한다.
- 도구함 스킬을 `~/.claude/skills/`로 옮기거나 `npx skills add`를 따로 돌리지 않는다(같은 이름 스킬이 생겨 엉킨다). 업데이트는 강의 키트 설치 스크립트로 한다.
- 실행 파일: auto-editor·yt-dlp는 파이썬 사용자 폴더(설치 스크립트가 명령 경로에 등록), Video2X는 윈도우만 `%LOCALAPPDATA%\video2x\video2x.exe`, Whisper는 `~/.local/bin/whisper-cli`. 경로가 안 잡히면 `python ~/claude-capcut-kit/install/setup.py --check`가 위치를 알려 준다.

## 단계별 지도
| 단계 | 도구 | 쓰는 법 | 등급 |
|---|---|---|---|
| 분석 | **Whisper** | 받아쓰기·자막 시각의 기준(윈도우 엔비디아 = CUDA, 애플 실리콘 = Metal) | 🟡 |
| 분석 | **Auto-Editor** | 소리 크기로 무음 후보만 뽑는다: `auto-editor 원본.mp4 --export v3 -o 분석.v3 --edit audio:threshold=0.04` → JSON의 `v` 구간(프레임 단위, 남길 곳). `plan_cuts.py` 무음 판단의 **교차 확인용**. 캡컷 파일은 만들지 못하고, 원본을 바꾸지 않는다. 말 중간 컷 금지 규칙은 그대로. 인텔 맥에는 설치하지 않는다 — 없으면 이 교차 확인은 건너뛴다 | 🟢 |
| 분석 | **yt-dlp** | 내가 올린 영상·참고 영상 받기(본인 영상·허락받은 영상만). `work_dir/참고/`에 저장 | 🟢 |
| 초안 | **Video2X**(윈도우만) | 1080p 미만 클립 화질 올리기 `video2x -i 입력 -o 출력 -p realesrgan -s 2`, 슬로모션용 프레임 채우기 `-p rife -m 2`. **원본은 두고 새 파일**, 필요한 짧은 클립만(느림, 그래픽카드 필요). 쓴 클립은 `촬영본표.json`에 "화질 올림" 표시. 맥은 공식판이 없어 쓰지 않는다 | 🟡 |
| 그래픽 | **Remotion Skills** `skill-library/remotion/` | 카드·브랜드 세트·자막 코드를 짤 때 `remotion-best-practices` → 필요한 하위 스킬(`remotion-markup`, `remotion-captions`, `remotion-render`)을 읽고 따른다 | 🟢 |
| 그래픽 | **Motion Skills** `skill-library/motion/` | 아이디어·타이밍 기준만: 이름표 `lower-thirds`, 쇼츠 자막 `caption-animation`·`short-form-video`, 글자 `kinetic-typography`, 말 장면 그래픽 `talking-head-b-roll`. 결과물은 우리 Remotion으로 만든다. 인트로·아웃트로는 **브랜드 세트가 우선**(`youtube-intro-outro`는 참고만) | 🟢 |
| 그래픽 | **Three.js Skills** `skill-library/threejs/` | 물건을 3D로 돌려 보여 줄 때처럼 꼭 필요할 때만 (Remotion `@remotion/three` 안에서) | 🟢 |
| 마무리 뒤 | **FFmpeg Skill** `skill-library/ffmpeg/ffmpeg-skill/` | 최종본 점검(소리 크기 LUFS·검은 화면·정지 화면·플랫폼 규격), 16:9→9:16 바꾸기. `python 스크립트` 방식으로 부른다(윈도우는 `python3` 대신 `python`) | 🟢 |

## 사용자가 말할 네 가지
1. **"(폴더) 컷편집 해줘"** → 이 스킬. 위 표의 분석·초안·그래픽 도구를 알아서 쓰고 보고서에 "무엇을/왜" 한 줄씩.
2. **"최종 검수해줘"**(캡컷에서 내보낸 mp4) → `final-check` 스킬.
3. **"참고 영상 봐줘 (링크)"** → `reference-video` 스킬.
4. **"브랜드 세트 만들어줘"**(로고 그림을 주며) → `brand-set` 스킬. 처음 한 번, 또는 세트를 더 만들 때.
