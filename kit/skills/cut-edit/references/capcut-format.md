# 캡컷 프로젝트(draft) 형식 메모

캡컷 맥 9.5~9.8(베타) 기준으로 직접 확인한 내용이다(윈도우 9.8.0도 같은 형식임을 확인). 공식 형식이 아니므로 캡컷이 크게 업데이트되면 다시 확인한다.
- 스크립트는 `draft_content.json`이 JSON으로 안 읽히면(암호화 버전) 아무것도 바꾸지 않고 멈추고, 확인된 버전(`capcut_lib.TESTED_VERSIONS`) 밖이면 경고한다.
- `make_project.py`가 계산한 `asr_offset`은 이제 `cutedit.json`이 아니라 `work_dir/.cutedit_state.json`에 저장된다(전에 cutedit.json에 써 둔 값도 그대로 읽힌다).

## 목차
1. 위치와 파일
2. 본문 구조 (트랙·조각·재료)
3. 시간 단위와 시각 변환
4. 글자(자막) 재료와 꾸밈 스위치
5. 영상·오디오·전환 재료
6. 캡컷이 스스로 만드는 파일과 주의점
7. 720p 변환본(agencycache)

## 1. 위치와 파일
- 프로젝트 저장 폴더(스크립트는 `capcut_lib.DRAFTS`로 자동 감지, `CUTEDIT_DRAFTS`로 바꿀 수 있음):
  - 맥: `~/Desktop/CapCut Drafts/<이름>/` (사용자 설정 위치. `root_meta_info.json`의 `root_path`/`draft_root_path` 확인)
  - 윈도우: `%LOCALAPPDATA%\CapCut\User Data\Projects\com.lveditor.draft\<이름>\`
- 프로젝트 목록: 맥 `~/Movies/CapCut/User Data/Projects/com.lveditor.draft/root_meta_info.json`, 윈도우는 위 폴더의 `root_meta_info.json`. **캡컷이 실행될 때 저장 폴더의 새 폴더를 스스로 목록에 올린다.** 직접 고칠 필요가 없다. 고치게 되면 캡컷 종료 상태에서 백업 후에만 한다.
- 본문: `draft_content.json`(루트)과 `Timelines/<타임라인ID>/draft_content.json`(같은 내용). **둘 다 같이 쓴다.**
- `Timelines/project.json`: `main_timeline_id`. `timeline_layout.json`에도 타임라인 ID가 있다.
- `draft_meta_info.json`: `draft_id`, `draft_name`, `draft_fold_path`, `tm_duration`, `draft_materials`(가져온 파일 목록).
- 복사해서 새 프로젝트를 만들면 새 draft/timeline/project ID를 붙이고 Timelines 하위 폴더 이름도 바꾼다.

## 2. 본문 구조
- `tracks[]`: `{id, type: video|text|audio|sticker, flag, segments[]}`. **뒤에 있는 트랙이 화면 위에 그려진다.** 메인 영상 = 첫 video 트랙.
- 조각(segment): `material_id`, `extra_material_refs[]`, `source_timerange{start,duration}`, `target_timerange{start,duration}`, `speed`, `volume`, `clip{scale,transform,alpha}`, `visible`, `render_index`, `track_render_index`.
- 영상 조각의 부속 재료(조각마다 새로 복제): speeds, placeholder_infos, canvases, material_animations, sound_channel_mappings, material_colors, loudnesses, vocal_separations. 텍스트 조각은 material_animations 하나.
- **캡컷은 저장할 때 영상 조각마다 영상 재료를 하나씩 둔다**(같은 id가 여러 번). 오류가 아니다. 경로를 바꿀 때는 `materials.videos` 전체를 바꾼다.
- 챕터 마커: `materials.time_marks[0].mark_items[] = {id, time_range{start,duration:0}, color, title}`.
- 캡컷 자동 자막의 **단어별 시각**: `extra_info.subtitle_fragment_info_list[].subtitle_cache_info`(JSON 문자열) → `sentence_list[].words[] {start_time, end_time(ms), text}`. 시각은 자동 자막을 뽑은 프로젝트의 타임라인 기준(원본 시각 = ms/1000 + 그 프로젝트 영상의 시작점 = `asr_offset`). 실제 말소리와 0.5초쯤 어긋날 수 있다.

## 3. 시간 단위
- 모두 **마이크로초**(1초 = 1,000,000). 캡컷 타임라인 fps는 30, DJI 원본은 29.97(1001/30000) — 원본 조각 경계는 원본 프레임에 맞춘다.
- 영상 시각 ↔ MP3/자막 시각: 캡컷에서 앞부분을 잘라 MP3를 뽑으면 시차가 생긴다. `analyze_audio.py`로 오디오 상호상관 측정(예: 29.7075초, MP3 인코더 지연 때문에 캡컷의 29.7333과 0.026초 차이). 처음·중간·끝에서 같아야 한다.
- 원본 → 편집본 시각은 메인 영상 조각을 거쳐 계산한다(`Project.source_to_timeline`). 사용자가 구간을 옮기거나 잘라도 맞는다.

## 4. 글자 재료
- `materials.texts[]`: `type`(subtitle|text), `content`(JSON 문자열: `{text, styles[]}`), `base_content`, `recognize_text`, `words`, `font_size`, `text_color`, `border_*`, `background_*`, `check_flag`, `use_effect_default_color`.
- style: `{fill:{content:{solid:{color:[r,g,b]}}}, font:{path,id}, range:[시작,끝](UTF-16 글자 수), size, bold, strokes[], shadows[], useLetterColor}`.
- **`check_flag`가 실제로 켜질 꾸밈을 정한다**: 7 기본, +8 테두리, +16 배경 상자, +32 그림자. (예: 15 = 테두리, 23 = 상자, 31 = 테두리+상자, 55 = 상자+그림자) 값이 7이면 테두리·상자 정보가 있어도 무시된다.
- 글자마다 다른 색을 쓰려면 style에 `useLetterColor: true`, 재료에 `use_effect_default_color: false`.
- 배경 상자(캡컷이 만든 값): `background_style: 2, background_round_radius: 0.3, background_alpha: ~0.47~0.6, background_color: "#000000"`.
- 위치: 조각 `clip.transform.y` (-1 아래 ~ 1 위). 본 자막 기본 -0.73, 사용자가 -0.81로 내림.
- **"%"가 든 글자에서 내보내기가 멈춘 적이 있다(원인 미확정, 외장하드 문제였을 수도).** 안전하게 "퍼센트/percent"로 바꿔 넣는다(`safe_text`).
- 자막 기본 꾸밈은 `subtitle-rules.md`의 확정값(2026-11-05)을 **처음부터 적용한다**(`vlog_polish.py`의 `vlog_sub`). `make_project`·`make_multi_project`는 문구와 시점만 넣으므로 그 뒤에 꼭 적용한다. 그 밖의 세부 꾸밈(색 강조, 위치 미세 조정)은 사용자가 캡컷에서 정하고, 스크립트는 첫 자막의 스타일을 이어받는다.

## 5. 영상·오디오·전환
- 영상 재료 주요 필드: `id, path, duration, width, height, material_name, has_audio, type: video|photo`.
- 투명 배경 ProRes 4444 .mov를 영상 재료로 넣으면 캡컷이 그대로 겹쳐 보여 준다.
- 배속: 조각 `speed` + speeds 재료의 `speed`를 같이 바꾸고, `target.duration = source.duration / speed`.
- 전환: `materials.transitions[]`(리소스 id와 캐시 경로 필요 — 이미 쓴 적 있는 전환만 복사 가능). **앞 조각**의 `extra_material_refs`에 넣는다.
- 로컬 오디오: 오디오 트랙, 재료 `type: extract_music` 또는 캡컷 음악 `music`, 부속 speeds/placeholder_infos/beats/sound_channel_mappings/vocal_separations(+audio_fades). 끼워 넣는 클립의 효과음은 영상 파일 안에 넣는 편이 간단하다.
- 캡컷 음악 라이브러리 곡은 유튜브 수익 창출·Content ID를 보장하지 않는다 → **쓰지 않는다**(유튜브 스튜디오 오디오 보관함 곡이나 BGM 없음).
- LUT를 프로젝트 파일에 넣는 형식은 확인 못 함 → .cube를 만들어 사용자가 캡컷 조정 → LUT → 가져오기.
- **조정·필터(사용자가 틀에서 쓴 형식, 2026-11-05 확인):** `adjust` 트랙 조각 = `material_id`가 `placeholders`(type adjust, name "조정1"), `extra_material_refs` = effects(type `brightness`, `value` 예 0.0698) + `hsl`. `filter` 트랙 조각 = `material_id`가 effects(type filter, 예 "크리스탈 클리어" value 0.80). 효과 리소스는 캐시(`Cache/effect/<id>`) 경로를 가리킨다. `add_grade.py`가 기준 프로젝트에서 복제한다. 다른 조정 항목(대비·채도 등)의 type 이름은 아직 못 봤다.

## 6. 캡컷이 만드는 파일과 주의점
- `.locked`(열려 있음), `draft.extra`(암호화된 캐시), `*.bak`, `template-2.tmp`, `Timelines/<id>/attachment/patch/mini_draft.json`(열었을 때 상태의 축약본), `common_attachment/attachment_id_mapping.json`.
- 프로젝트를 복사하거나 본문을 바꾸면 이 파일들은 옛 내용이라 **지운다**(`clean_caches`). 캡컷이 다시 만든다.
- **캡컷이 켜져 있을 때 본문을 바꾸면 캡컷이 저장하면서 덮어쓴다.** 항상 종료 확인(`require_closed()`) → 백업 → 수정. 창을 닫아도 프로세스가 남을 수 있다(맥 ⌘Q, 윈도우 작업 표시줄 아이콘 오른쪽 클릭 → 창 닫기, 그래도 남으면 작업 관리자에서 CapCut 종료).
- 사용자가 후반편집 중인 프로젝트는 **다시 만들지 말고**, 최신 파일을 읽어 필요한 트랙만 고친다.

## 7. 720p 변환본(agencycache)
- 맥(인텔)은 4K HEVC를 `~/Movies/CapCut/User Data/Cache/agencycache/<md5(NFC 경로)>_1280_720.mp4`로 변환해 재생한다(26분 4K에 약 40분). 윈도우 캐시는 `%LOCALAPPDATA%\CapCut\User Data\Cache\` — 이 컴퓨터에서 같은 변환본을 만드는지는 아직 확인 못 함.
- 짝인 `.agency` 파일: `{"data":{converter_height,converter_width,source_path,target_path}, source_modifyTime, source_size, target_modifyTime, target_size, verify}`. `verify` = 콤팩트 JSON(`ensure_ascii=False`)으로 직렬화한 `data`의 MD5.
- **원본을 새로 인코딩한 파일(소리 정리본 등)로 바꾸면 변환을 다시 해야 해서 미리보기가 멈춘다.** 원본 촬영 파일을 그대로 쓰고, 소리는 캡컷의 음량 정규화·노이즈 감소로 정리한다.
- 외장하드(exFAT)는 경로를 NFD로 돌려준다. 파일 찾기는 파이썬 `unicodedata.normalize('NFC', …)`로, 셸 와일드카드(`*`)는 한글 이름에 안 맞을 수 있다.

## 8. 윈도우 데스크탑 틀 프로젝트 (2026-11-09 프로젝터 리뷰)
- 이 컴퓨터에는 기존 프로젝트가 없어 틀을 사용자에게 받았다. 보관본: 내 캡컷 틀 프로젝트(영상 1·자막 1(학교안심 바른돋움)·조정(밝기)·오디오 1, 필터 없음).
- 새 영상에서 캡컷 폴더에 틀이 없으면 이 폴더를 `com.lveditor.draft/틀`으로 복사해 `base_project`, `CUTEDIT_STYLE_REF`, `CUTEDIT_AUDIO_REF`, `add_grade --ref`에 쓴다(사용자에게 다시 부탁하지 않는다).
- 틀을 받을 때 주의: 영상은 미디어 목록이 아니라 **타임라인**에, 조정 레이어는 **밝기 슬라이더를 움직여야** 밝기 항목이 저장된다.
