#!/usr/bin/env python3
"""브이로그 후처리(여행 브이로그에서 만든 예시 — 챕터 제목·태그 문구·앵커 문구는 영상마다 아래 상수를 고쳐 쓴다): 자막 꾸밈 · 장소 태그 · BGM · 마무리 문구.

사용법: python3 vlog_polish.py <프로젝트 이름> [--tour]  (작업 폴더에 polish.py로 복사해 상수를 고쳐 쓰기도 한다)   (캡컷 종료 필요. 백업은 output/캡컷백업에 만든다)
  --tour : 숙소 투어 프로젝트(자막 꾸밈만 적용)
꾸밈(사용자가 v2에서 직접 고친 최종값): 흰 글자 + 검은 외곽선 + 그림자 + 반투명 검은 상자(0.78), 학교안심 바른돋움, 크기 5, 아래 -0.80.
"""
import copy, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from capcut_lib import Project, require_closed, validate, set_text, uid, fmt, nfc

NAME = sys.argv[1]
TOUR = '--tour' in sys.argv
WORK = os.getcwd()  # 작업 폴더(output)에서 실행. 태그 영상은 WORK/remotion/tags, 백업은 WORK/캡컷백업
TAGS = os.path.join(WORK, 'remotion', 'tags')
require_closed()
p = Project(NAME)
bk = p.backup('polish전', WORK)
print('백업:', bk)
d, mats = p.d, p.mats
ref = Project(os.environ.get('CUTEDIT_STYLE_REF', '틀'))  # 자막 폰트·BGM 재료를 빌려 올 프로젝트(새 컴퓨터는 그 컴퓨터에서 만든 틀 프로젝트 이름)
rbi = ref.by_id()
tmpl = copy.deepcopy(rbi[ref.main_subs()['segments'][0]['material_id']][1])  # 폰트 정보(바른돋움) 구조만 빌린다


def vlog_sub(m, size=5.0):
    """글자 재료 m을 이번 영상용 자막 꾸밈으로 교체(문구·id 유지)."""
    text = json.loads(m['content'])['text']
    n = copy.deepcopy(tmpl)
    n['id'] = m['id']
    set_text(n, text)
    n.update(font_size=size, check_flag=63, has_shadow=True, shadow_color='#000000', shadow_alpha=0.55,
             shadow_smoothing=0.45, shadow_distance=4.0, shadow_angle=-45.0, border_color='#000000', border_width=0.07,
             background_alpha=0.78, background_style=2, background_color='#000000', background_round_radius=0.3,
             background_width=0.14, background_height=0.14, bold_width=0.008)
    for key in ('content', 'base_content'):
        if n.get(key):
            c = json.loads(n[key]); st = c['styles'][0]
            st['size'] = size
            st['strokes'] = [{'content': {'render_type': 'solid', 'solid': {'color': [0, 0, 0]}}, 'mode': 0, 'width': 0.07}]
            n[key] = json.dumps(c, ensure_ascii=False, separators=(',', ':'))
    return n


vtrack = p.main_video()
ttrack = p.main_subs()
tmap = {m['id']: i for i, m in enumerate(mats['texts'])}
for s in ttrack['segments']:
    i = tmap[s['material_id']]
    # 화면에 보이는 크기 = 글자 크기 × 클립 배율. 윈도우 틀(틀)은 배율 0.33이라 크기 5를 넣으면 1/3로 작아졌다
    # (2026-11-09 프로젝터 리뷰: 사용자가 222줄을 전부 15로 고침). 보이는 크기를 5로 맞춘다(맥 틀은 배율 1 → 그대로 5).
    _sc = ((s.get('clip') or {}).get('scale') or {}).get('x') or 1.0
    mats['texts'][i] = vlog_sub(mats['texts'][i], size=round(5.0 / _sc, 1))
    s['clip']['transform']['y'] = -0.80
print('자막', len(ttrack['segments']), '개 꾸밈 적용')

if TOUR:
    SEC = 1e6
    bi = p.by_id()
    ANCH = [('웨스트힐이라는', 1), ('스위트룸 묵고', 2), ('온수 추가해서 5만원', 3), ('100만원짜리', 4), ('10시 개장인데', 5),
            ('아쿠아 슈즈 여기 이용', 6), ('히노키 시설', 7), ('겨울이 제일 좋은 것', 8)]
    vseg0 = copy.deepcopy(vtrack['segments'][0]); vmat0 = copy.deepcopy(bi[vseg0['material_id']][1])
    otrack = copy.deepcopy(vtrack); otrack['id'] = uid(); otrack['segments'] = []; otrack['flag'] = 2; otrack['name'] = '정보 태그'
    DUR = 3500000
    for key, k in ANCH:
        cue = next((x for x in ttrack['segments'] if key in p.text_of(x)), None)
        if cue is None:
            print('앵커 못 찾음:', key); continue
        t0 = cue['target_timerange']['start']
        f = os.path.join(TAGS, f'TourTag{k}.mov')
        assert os.path.exists(f), f
        m = copy.deepcopy(vmat0)
        m.update(id=uid(), path=f, material_name=os.path.basename(f), duration=DUR, width=1920, height=1080, has_audio=False, type='video')
        mats['videos'].append(m)
        sg = copy.deepcopy(vseg0)
        sg.update(id=uid(), material_id=m['id'], source_timerange={'start': 0, 'duration': DUR},
                  target_timerange={'start': t0, 'duration': DUR}, speed=1.0, volume=1.0, visible=True)
        sg['clip'] = {'scale': {'x': 1.0, 'y': 1.0}, 'rotation': 0.0, 'transform': {'x': 0.0, 'y': 0.0},
                      'flip': {'vertical': False, 'horizontal': False}, 'alpha': 1.0}
        sg['extra_material_refs'] = p.clone_refs(vseg0)
        otrack['segments'].append(sg)
        print('정보 태그', k, fmt(t0))
    otrack['segments'].sort(key=lambda x: x['target_timerange']['start'])
    # 이미 있는 다른 트랙(카드·챕터·나레이션 등)은 지우지 않는다. 같은 이름의 이전 결과만 바꾼다
    rest = [t for t in d['tracks'] if t is not vtrack and t is not ttrack and t.get('name') != '정보 태그']
    d['tracks'] = [vtrack, otrack, *rest, ttrack]
    for i, t in enumerate(d['tracks']):
        for sg in t['segments']:
            sg['track_render_index'] = i
            if t is otrack: sg['render_index'] = 1
            elif t['type'] == 'text': sg['render_index'] = 14000 + i

if not TOUR:
    total = d['duration']
    marks = sorted(mats['time_marks'][0]['mark_items'], key=lambda x: x['time_range']['start'])
    mstart = {x['title']: x['time_range']['start'] for x in marks}
    bi = p.by_id()
    segs = vtrack['segments']

    def fname(s):
        m = bi[s['material_id']][1]
        return nfc(os.path.basename(m['path']))

    # ---- 1) 장소 태그 (투명 영상 겹치기)
    SEC = 1e6
    cue0 = next(s for s in ttrack['segments'] if '웨스트힐' in p.text_of(s))['target_timerange']['start']
    chap_tag = [('여수 가는 길', 2), ('풀빌라 첫날 밤', 3), ('풀빌라의 아침', 4), ('여수 게장 한상', 5), ('여수 시내 산책', 6),
                ('웅천 캠핑장과 노을', 7), ('해산물 저녁과 노래방', 8), ('마지막 점심과 귀갓길', 9)]
    tags = [(1, cue0)]
    for title, k in chap_tag:
        t0 = mstart[title] + int(2.7 * SEC)
        if title == '여수 게장 한상':
            t0 += int(5.0 * SEC)  # 지도 애니메이션 글자와 겹치지 않게
        tags.append((k, t0))
    vseg0 = copy.deepcopy(segs[0]); vmat0 = copy.deepcopy(bi[vseg0['material_id']][1])
    otrack = copy.deepcopy(vtrack); otrack['id'] = uid(); otrack['segments'] = []; otrack['flag'] = 2; otrack['name'] = '장소 태그'
    DUR = 3500000
    for k, t0 in tags:
        f = os.path.join(TAGS, f'PlaceTag{k}.mov')
        assert os.path.exists(f), f
        m = copy.deepcopy(vmat0)
        m.update(id=uid(), path=f, material_name=os.path.basename(f), duration=DUR, width=1920, height=1080, has_audio=False, type='video')
        mats['videos'].append(m)
        s = copy.deepcopy(vseg0)
        s.update(id=uid(), material_id=m['id'], source_timerange={'start': 0, 'duration': DUR},
                 target_timerange={'start': t0, 'duration': DUR}, speed=1.0, volume=1.0, visible=True)
        s['clip'] = {'scale': {'x': 1.0, 'y': 1.0}, 'rotation': 0.0, 'transform': {'x': 0.0, 'y': 0.0},
                     'flip': {'vertical': False, 'horizontal': False}, 'alpha': 1.0}
        s['extra_material_refs'] = p.clone_refs(vseg0)
        otrack['segments'].append(s)
    otrack['segments'].sort(key=lambda s: s['target_timerange']['start'])
    print('장소 태그', len(tags), '개:', [(k, fmt(t)) for k, t in tags])

    # ---- 2) BGM: 말·노래·챕터 효과음이 없는 구간에만 낮게
    GOOD = {'여수 가는 길', '풀빌라의 아침', '여수 게장 한상', '여수 시내 산책', '웅천 캠핑장과 노을', '마지막 점심과 귀갓길'}
    bounds = [(x['title'], x['time_range']['start']) for x in marks] + [(None, total)]
    allowed = []
    for (title, a), (_, b) in zip(bounds, bounds[1:]):
        if title not in GOOD:
            continue
        for s in segs:
            s0 = s['target_timerange']['start']; s1 = s0 + s['target_timerange']['duration']
            if s0 < a or s1 > b:
                continue
            n = fname(s)
            if n.startswith('Chapter') or n.startswith('band_video') or n.startswith('20261018_100637'):
                continue
            allowed.append([s0, s1])
    talk = [(s['target_timerange']['start'] - 0.6 * SEC, s['target_timerange']['start'] + s['target_timerange']['duration'] + 0.4 * SEC)
            for s in ttrack['segments']]
    # 허용 구간에서 말(자막) 구간을 뺀다
    wins = []
    for a, b in allowed:
        cur = [(a, b)]
        for ta, tb in talk:
            nxt = []
            for x, y in cur:
                if tb <= x or ta >= y:
                    nxt.append((x, y))
                else:
                    if ta > x: nxt.append((x, ta))
                    if tb < y: nxt.append((tb, y))
            cur = nxt
        wins += cur
    wins.sort()
    merged = []
    for a, b in wins:  # 이어진 것은 합친다
        if merged and a - merged[-1][1] < 0.3 * SEC:
            merged[-1][1] = b
        else:
            merged.append([a, b])
    merged = [(a, b) for a, b in merged if b - a >= 10 * SEC]
    ra = next(t for t in ref.d['tracks'] if t['type'] == 'audio')
    rseg = ra['segments'][0]
    amat0 = copy.deepcopy(rbi[rseg['material_id']][1])
    MUSIC = amat0['duration']
    atrack = copy.deepcopy(ra); atrack['id'] = uid(); atrack['segments'] = []; atrack['name'] = 'BGM'
    cum = 0
    for a, b in merged:
        a += int(0.2 * SEC); b -= int(0.2 * SEC)
        while b - a > 1000:
            dur = min(b - a, 80 * SEC)
            src = min(cum, MUSIC - dur)
            am = copy.deepcopy(amat0); am['id'] = uid(); mats.setdefault('audios', []).append(am)
            s = copy.deepcopy(rseg)
            s.update(id=uid(), material_id=am['id'], source_timerange={'start': int(src), 'duration': int(dur)},
                     target_timerange={'start': int(a), 'duration': int(dur)}, volume=0.30, speed=1.0)
            refs = []
            for r in rseg['extra_material_refs']:
                k, x = rbi[r]
                x = copy.deepcopy(x); x['id'] = uid()
                if k == 'audio_fades':
                    x['fade_in_duration'] = 800000; x['fade_out_duration'] = 1200000
                mats.setdefault(k, []).append(x); refs.append(x['id'])
            s['extra_material_refs'] = refs
            atrack['segments'].append(s)
            cum += dur; a += dur
            if cum >= MUSIC - 5 * SEC:
                cum = 0
    print('BGM 구간', len(atrack['segments']), '개, 합', fmt(sum(s['target_timerange']['duration'] for s in atrack['segments'])))

    # ---- 3) 마무리 문구
    cta_t = vlog_sub(mats['texts'][0], size=round(8.0 / (((ttrack['segments'][0].get('clip') or {}).get('scale') or {}).get('x') or 1.0), 1))  # 보이는 크기 8
    cta_t['id'] = uid()
    set_text(cta_t, '좋아요 · 구독 · 알림 설정 부탁드려요')
    mats['texts'].append(cta_t)
    ctrack = copy.deepcopy(ttrack); ctrack['id'] = uid(); ctrack['segments'] = []; ctrack['name'] = '마무리 문구'
    cs = copy.deepcopy(ttrack['segments'][0])
    cs.update(id=uid(), material_id=cta_t['id'], target_timerange={'start': total - int(5.0 * SEC), 'duration': int(4.0 * SEC)})
    cs['extra_material_refs'] = p.clone_refs(ttrack['segments'][0])
    cs['clip']['transform']['y'] = -0.45
    ctrack['segments'].append(cs)

    # 트랙 순서: 메인 영상 → 장소 태그 → 자막 → 마무리 문구 → BGM
    # 이미 있는 다른 트랙은 지우지 않는다. 같은 이름의 이전 결과(다시 실행한 경우)만 바꾼다
    rest = [t for t in d['tracks'] if t is not vtrack and t is not ttrack and t.get('name') not in ('장소 태그', '마무리 문구', 'BGM')]
    d['tracks'] = [vtrack, otrack, *rest, ttrack, ctrack, atrack]
    for i, t in enumerate(d['tracks']):
        for s in t['segments']:
            s['track_render_index'] = i
            if t['type'] == 'video' and t is otrack:
                s['render_index'] = 1
            elif t['type'] == 'text':
                s['render_index'] = 14000 + i

p.save()
meta_p = os.path.join(p.dir, 'draft_meta_info.json')
errs = validate(d)
print('완료:', NAME, '| 길이', fmt(d['duration']), '| 검증 오류:', errs or '없음')
