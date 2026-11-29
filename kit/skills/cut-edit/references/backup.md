# 백업 — 무엇이 어디에 저장되나, 복구하는 법

## 저장되는 것
| 무엇 | 어디 | 방식 |
|---|---|---|
| 편집 절차·규칙·스크립트·학습기록·profiles | `~/.claude/skills/cut-edit/` | git(내 컴퓨터 안) |
| Remotion 카드 코드·테마·브랜드 세트 코드 | `~/remotion-cards/` | git(내 컴퓨터 안). 큰 파일(node_modules, out)은 제외 |
| 최종 검수·참고 영상 스킬 | `~/.claude/skills/final-check/`, `reference-video/` | 강의 키트에서 다시 설치 가능 |

- 저장: 스킬이나 리모션 코드를 고친 작업 끝에 `python ~/.claude/skills/cut-edit/scripts/save_backup.py -m "바꾼 것 한 줄"`.
- 다른 드라이브(외장하드·USB)에 사본: `python ~/.claude/skills/cut-edit/scripts/save_backup.py --mirror "<외장하드 폴더>"` → 날짜가 붙은 `.bundle` 파일이 생긴다(기존 파일은 지우지 않음).

## 저장 안 되는 것
- 영상마다 만든 작업 결과(`<영상 폴더>/output`), 캡컷 프로젝트, 렌더한 영상(`~/remotion-cards/out`). 영상 폴더째 따로 보관한다.

## 복구
- `.bundle` 파일을 `git -c core.autocrlf=false clone <파일>.bundle <새 폴더>`로 풀고, 스킬은 `~/.claude/skills/cut-edit`에, 리모션은 `~/remotion-cards`에 둔다.
- 컴퓨터를 새로 바꿨다면 먼저 강의 키트를 설치("설치해줘")한 뒤 위 폴더를 덮어쓴다.
