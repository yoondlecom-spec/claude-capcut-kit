#!/usr/bin/env python3
"""영상 맨 끝으로 잘못 옮겨진 구간을 원래 자리로 되돌린다 (모든 트랙을 함께 옮겨 싱크 유지).

메인 영상에서 원본 순서가 뒤바뀐 마지막 구간(원본 시각이 앞쪽인 조각들)을 찾아,
원본 순서상 들어가야 할 위치에 끼워 넣는다. 그 사이 요소들은 구간 길이만큼 뒤로 민다.
원본 시각 비교는 메인 영상에서 가장 많이 쓰인 원본 파일의 조각만 쓴다(챕터 영상처럼 끼워 넣은 클립은 무시).
촬영본이 여럿인 브이로그처럼 원본 파일이 고르게 섞인 프로젝트는 판단이 불가능해 중단한다.
사용법: CUTEDIT_WORK=<work_dir> python3 fix_order.py [--dry-run] <캡컷 프로젝트 이름>   (적용은 캡컷 종료 필요)
"""
import collections, json, os, shutil, sys, time

HERE = os.environ.get("CUTEDIT_WORK", os.getcwd())
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from capcut_lib import DRAFTS, check_version, clean_caches, load_draft, require_closed, validate

NAME = sys.argv[-1] if len(sys.argv) > 1 and not sys.argv[-1].startswith('--') else ''
if not NAME:
    sys.exit('사용법: python3 fix_order.py [--dry-run] <캡컷 프로젝트 이름>')
PROJECT = os.path.join(DRAFTS, NAME)
DRY = '--dry-run' in sys.argv

d = load_draft(os.path.join(PROJECT, 'draft_content.json'))
check_version(d, NAME)
video = sorted(next(t for t in d['tracks'] if t['type'] == 'video')['segments'], key=lambda s: s['target_timerange']['start'])
src = lambda s: s['source_timerange']['start']
tgt = lambda s: s['target_timerange']['start']
end = lambda s: s['target_timerange']['start'] + s['target_timerange']['duration']
fmt = lambda u: f"{int(u / 6e7)}:{u / 1e6 % 60:05.2f}"

# 기준 원본 파일 = 메인 트랙에서 가장 많이 쓰인 파일
paths = {m['id']: m.get('path') for m in d['materials'].get('videos', [])}
cnt = collections.Counter(paths.get(s['material_id']) for s in video)
main_path, n_main = cnt.most_common(1)[0]
if n_main < len(video) * 0.7:
    sys.exit('메인 영상에 원본 파일이 여러 개 섞여 있어 원래 순서를 판단할 수 없습니다(촬영본 1개짜리 프로젝트용). 캡컷에서 직접 옮겨 주세요.')
idx = [i for i, s in enumerate(video) if paths.get(s['material_id']) == main_path]

# 뒤쪽에서 원본 시각이 갑자기 앞으로 돌아간 지점 = 옮겨진 구간의 시작
k = next((idx[n] for n in range(1, len(idx)) if src(video[idx[n]]) < src(video[idx[n - 1]]) - 60e6), None)
if k is None:
    sys.exit('원본 순서가 뒤바뀐 구간을 찾지 못했습니다. 고칠 것이 없습니다.')
block = video[k:]
B0, B1 = tgt(block[0]), end(block[-1])
# 원본 순서상 끼워 넣을 자리: 구간 첫 조각보다 원본 시각이 큰 첫 조각 앞
j = next((i for i in idx if i < k and src(video[i]) > src(block[0])), None)
if j is None:
    sys.exit('끼워 넣을 자리를 찾지 못했습니다. 캡컷에서 직접 옮겨 주세요.')
P = tgt(video[j])
L = B1 - B0
print(f'옮길 구간 {fmt(B0)}~{fmt(B1)} ({L / 1e6:.1f}초, 조각 {len(block)}개) → {fmt(P)} 자리로')


def shift(t):  # 편집본 시각을 새 시각으로
    if B0 <= t < B1:
        return t - B0 + P
    if P <= t < B0:
        return t + L
    return t


straddle = []
for ti, t in enumerate(d['tracks']):
    for s in t['segments']:
        a, b = tgt(s), end(s)
        for cut in (P, B0):
            if a < cut < b - 1000:
                if b - cut < 0.3e6:  # 경계를 살짝 넘긴 것은 끝을 경계에 맞춘다
                    s['target_timerange']['duration'] = cut - a
                    if 'source_timerange' in s and s['source_timerange']:
                        s['source_timerange']['duration'] = round((cut - a) * s.get('speed', 1.0))
                    print(f'  끝 맞춤: 트랙{ti} {fmt(a)}~{fmt(b)} → ~{fmt(cut)}')
                else:
                    straddle.append((ti, t['type'], fmt(a), fmt(b)))
print('경계에 걸친 요소:', straddle or '없음')
if DRY:
    sys.exit(0)

require_closed()
if straddle:
    sys.exit('경계에 걸친 요소가 있어 중단합니다.')
backup = os.path.join(HERE, '캡컷백업', time.strftime(f'{NAME}_구간이동전_%Y%m%d_%H%M%S'))
shutil.copytree(PROJECT, backup)

for t in d['tracks']:
    for s in t['segments']:
        s['target_timerange']['start'] = shift(tgt(s))
    t['segments'].sort(key=tgt)
for g in d['materials'].get('time_marks', []) or []:
    for it in g.get('mark_items', []):
        it['time_range']['start'] = shift(it['time_range']['start'])

tid = json.load(open(os.path.join(PROJECT, 'Timelines', 'project.json'), encoding='utf-8'))['main_timeline_id']
for p in [os.path.join(PROJECT, 'draft_content.json'), os.path.join(PROJECT, 'Timelines', tid, 'draft_content.json')]:
    if os.path.exists(os.path.dirname(p)):
        with open(p, 'w', encoding='utf-8') as f:
            json.dump(d, f, ensure_ascii=False, separators=(',', ':'))
clean_caches(PROJECT, tid)
print('적용 완료. 백업:', backup, '| 검증 오류:', validate(d) or '없음')
