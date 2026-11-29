#!/usr/bin/env python3
"""4단계 본 자막(맨 아래) 정리. 사용자가 확정한 규칙(references/subtitle-rules.md):
  resegment  단어 단위로 다시 나눠 문장 끝에서 끊는다(챕터 첫 문구 앞에서는 반드시 끊음)
  fillers    말버릇 추임새(예·네·음·어·응·아·요·자·뭐·ㅎ)를 글자에서 뺀다(소리는 그대로)
  white      글자 색을 모두 흰색으로(노란 강조 없음)
사용자가 손본 폰트·크기·위치·배경은 유지한다.
사용법: python3 subs.py <resegment|fillers|white> [cutedit.json] [--dry-run]   (적용은 캡컷 종료 필요)
"""
import bisect, copy, json, os, re, sys
sys.path.insert(0, os.path.dirname(__file__))
from capcut_lib import Project, load_config, require_closed, set_text, uid, validate, fmt

cmd = sys.argv[1]
args = [a for a in sys.argv[2:] if not a.startswith('--')]
DRY = '--dry-run' in sys.argv
cfg = load_config(args[0] if args else None)
p = Project(cfg['project_name'])
mats = p.mats
texts = {x['id']: x for x in mats['texts']}
main = p.main_subs()
subs = sorted(main['segments'], key=lambda s: s['target_timerange']['start'])
text_of = lambda s: json.loads(texts[s['material_id']]['content'])['text'].strip()
FILLERS = set(cfg.get('fillers', ['예', '네', '음', '어', '응', '아', '요', '자', '뭐', 'ㅎ']))


def finish(label):
    if DRY:
        sys.exit(0)
    require_closed()
    print('백업:', p.backup(label, cfg['work_dir']))
    p.save()
    print('검증 오류:', validate(p.d) or '없음')


if cmd == 'white':
    n = 0
    for s in subs:
        m = texts[s['material_id']]
        for key in ('content', 'base_content'):
            if m.get(key):
                c = json.loads(m[key])
                n += key == 'content' and any(min(st['fill']['content']['solid']['color']) < 0.99 for st in c['styles'])
                for st in c['styles']:
                    st['fill']['content']['solid']['color'] = [1.0, 1.0, 1.0]
                m[key] = json.dumps(c, ensure_ascii=False, separators=(',', ':'))
        m['text_color'] = '#FFFFFF'
    print(f'색이 들어간 자막 {n}개 → 흰색')
    finish('흰색변경전')

elif cmd == 'fillers':
    clean = lambda t: ' '.join(w for w in t.split() if w.strip('.,!?…~') not in FILLERS)
    changed, empty = [], []
    for s in subs:
        old = text_of(s); new = clean(old)
        if new != old:
            (changed if new else empty).append((s, old, new))
    print(f'자막 {len(subs)}개 중 {len(changed) + len(empty)}개 수정, 지워지는 자막 {len(empty)}개')
    for s, old, new in changed[:10]:
        print(f'  {fmt(s["target_timerange"]["start"])} {old} → {new}')
    for s, _, new in changed:
        set_text(texts[s['material_id']], new)
    drop = {r for s, _, _ in empty for r in [s['material_id'], *s['extra_material_refs']]}
    main['segments'] = [s for s in main['segments'] if s['material_id'] not in drop]
    p.drop_unused(drop)
    finish('추임새제거전')

elif cmd == 'resegment':
    MAX_CHARS, MIN_CHARS, GAP, JUMP, MIN_DUR = cfg.get('sub_max_chars', 32), 4, 0.6, 2.0, 0.6
    END_RE = re.compile(r'(요|다|죠|까|니다)$')
    NOT_END = {'다', '요', '까', '그다', '한다'}
    SOFT_AFTER = re.compile(r'(는데|은데|인데|고|서|면|니까|지만|가지고|해서|해도|면서)$')
    SOFT_BEFORE = {'그리고', '근데', '그래서', '그러면', '그런데', '그다음에', '그다음', '왜냐하면', '그러니까', '물론', '그럼'}
    is_end = lambda w: len(w.strip('.,!?…~')) >= 2 and w.strip('.,!?…~') not in NOT_END and not w.startswith('요') and bool(END_RE.search(w.strip('.,!?…~')))
    vsegs = sorted(p.main_video()['segments'], key=lambda s: s['target_timerange']['start'])

    def seg_index(t_us):
        return next((i for i, s in enumerate(vsegs) if s['target_timerange']['start'] <= t_us < s['target_timerange']['start'] + s['target_timerange']['duration']), None)

    # 캡컷 자동 자막의 단어별 시각(틀 타임라인 기준) → 원본 → 지금 편집본
    asr = []
    for frag in p.d.get('extra_info', {}).get('subtitle_fragment_info_list', []):
        for sent in json.loads(frag.get('subtitle_cache_info') or '{}').get('sentence_list', []):
            for w in sent.get('words', []):
                if w['text'].strip():
                    a = p.source_to_timeline(round((w['start_time'] / 1000 + cfg.get('asr_offset', 0)) * 1e6))
                    b = p.source_to_timeline(round((w['end_time'] / 1000 + cfg.get('asr_offset', 0)) * 1e6))
                    if a is not None:
                        asr.append((a / 1e6, (b if b is not None and b >= a else a + 200000) / 1e6))
    asr.sort(); starts = [a for a, _ in asr]
    words = []
    for s in subs:  # 지금 자막 글자 + 단어 기록으로 단어마다 시각
        st, en = s['target_timerange']['start'] / 1e6, (s['target_timerange']['start'] + s['target_timerange']['duration']) / 1e6
        ws = text_of(s).split()
        if not ws:
            continue
        inside = asr[bisect.bisect_left(starts, st - 0.15):bisect.bisect_right(starts, en + 0.05)]
        total, pos = sum(len(w) for w in ws), 0
        for w in ws:
            f0, f1 = pos / total, (pos + len(w)) / total
            if inside:
                ia = min(int(f0 * len(inside)), len(inside) - 1); ib = min(max(int(f1 * len(inside)) - 1, ia), len(inside) - 1)
                a, b = max(inside[ia][0], st), min(inside[ib][1], en)
            else:
                a, b = st + (en - st) * f0, st + (en - st) * f1
            words.append([w, a, max(b, a + 0.05), seg_index(round(a * 1e6)), False])
            pos += len(w)
    # 챕터 첫 문구(글자)로 경계 강제 - 단어별 시각은 0.5초쯤 어긋날 수 있다
    for ch in cfg.get('chapters', []):
        mp3, cue = ch[0], ch[2] if len(ch) > 2 else None
        if not cue:
            continue
        t = p.source_to_timeline(round((mp3 + cfg['offset']) * 1e6)); toks = cue.split()
        hits = [i for i in range(len(words) - len(toks) + 1) if [x[0] for x in words[i:i + len(toks)]] == toks and t and abs(words[i][1] - t / 1e6) < 6]
        if hits:
            words[min(hits, key=lambda i: abs(words[i][1] - t / 1e6))][4] = True
        else:
            print('챕터 문구를 못 찾음:', cue)
    # 나누기 규칙은 공통 모듈 sub_segment.py 하나에만 있다(subtitle-rules.md "정리"). 여기서는 반드시 끊을 곳만 알려 준다.
    from sub_segment import segment
    breaks = set()
    for i in range(1, len(words)):
        prev, w = words[i - 1], words[i]
        jump = prev[3] is not None and w[3] is not None and prev[3] != w[3] and abs(
            vsegs[w[3]]['source_timerange']['start'] - (vsegs[prev[3]]['source_timerange']['start'] + vsegs[prev[3]]['source_timerange']['duration'])) > JUMP * 1e6
        if jump or w[4]: breaks.add(i)
    out = [(a, b, t) for a, b, t, _ in segment([(w[1], w[2], w[0]) for w in words], breaks=breaks)]
    ends = sum(1 for *_, t in out if is_end(t.split()[-1]))
    print(f'자막 {len(subs)}개 → {len(out)}개 (평균 {sum(len(t) for *_, t in out) / len(out):.0f}자, 문장 끝으로 끝남 {ends}개)')
    if DRY:
        for a, _, t in out[30:45]:
            print(f'  {int(a // 60)}:{a % 60:04.1f} {t}')
    tseg, tmat = copy.deepcopy(subs[0]), copy.deepcopy(texts[subs[0]['material_id']])
    bi = p.by_id()
    old ={r for s in subs for r in [s['material_id'], *s['extra_material_refs']]}
    for k, v in mats.items():
        if isinstance(v, list):
            mats[k] = [x for x in v if not (isinstance(x, dict) and x.get('id') in old)]
    new = []
    for a, b, t in out:
        m = copy.deepcopy(tmat); m['id'] = uid(); set_text(m, t); mats['texts'].append(m)
        s = copy.deepcopy(tseg); s.update(id=uid(), material_id=m['id'], target_timerange={'start': round(a * 1e6), 'duration': round((b - a) * 1e6)})
        refs = []
        for r in tseg['extra_material_refs']:
            k, x = bi[r]; x = copy.deepcopy(x); x['id'] = uid(); mats[k].append(x); refs.append(x['id'])
        s['extra_material_refs'] = refs; new.append(s)
    main['segments'] = new
    finish('자막나누기전')
else:
    sys.exit('명령: resegment | fillers | white')
