#!/usr/bin/env python3
"""자막 나누기 공통 모듈 — references/subtitle-rules.md의 "정리" 규칙을 코드로 옮긴 것(규칙의 단 하나의 구현).
자막을 만드는 스크립트는 모두 이것을 쓴다(영상마다 따로 짜지 않는다). 출고 검사(release_check.py)도 같은 판정을 쓴다.

규칙
  1. 문장 단위: 문장 끝 단어(. ? ! 또는 ~요/다/죠/까/니다/네/지…) 뒤에서 반드시 끊는다. 한 줄에 다음 문장의 앞부분을 붙이지 않는다.
  2. 0.6초 넘는 쉼에서도 끊는다.
  3. 한 문장이 MAX(32자)를 넘으면 문장 안에서 나눈다: "~는데/~고/~서/~면/~니까/~지만" 뒤, "그리고/근데/그래서…" 앞을 우선,
     양쪽 길이가 비슷하게. 조각은 MIN(6자) 이상.
  4. 추임새(음·어·아…) 단어는 글자에서 뺀다(소리는 그대로).
  5. 짧은 줄(1초 미만 또는 6자 이하)은 **완결된 문장끼리만** 이웃 문장과 합친다(합쳐서 MAX 이하, 틈 1초 이하). 문장 조각은 다른 문장과 합치지 않는다.
     뒤 문장이 마침표로만 끝나고 글자로는 끝처럼 안 보이면("폴딩 토치.") 합치지 않는다 — 자막엔 문장부호가 없어 문장 중간처럼 읽힌다.
  교정(fix)은 문장부호를 지운 뒤에도 '지우는 교정'만 한 번 더 건다(쉼표가 끼어 못 맞춘 줄).
  6. 시각: 끝 = 마지막 단어 끝 + 0.15초(다음 줄 시작을 넘지 않음), 0.6초보다 짧으면 뒤 틈으로 늘린다.
"""
import re

MAX, MIN, GAP = 32, 6, 0.6
FILLERS = {'음', '어', '아', '으', '엄', '흠', '에', '응', '어어', '음음', '허', '흐'}
END_RE = re.compile(r'(요|다|죠|까|니다|네|래|군|잖아|거든|더라|거야|이야|니야|시오)$')
# "~지"(~까지·~지만)와 "~야"(봐야·해야)는 이음말이 많아 뺀다 — "~거야·~이야"만 끝. 반말 끝 "~잖아·~거든·~더라"는 끝(쉽겟 검토). 물음표·느낌표가 있으면 끝.
NOT_END = {'다', '요', '까', '그다', '한다면', '지', '네', '야', '이다'}  # 단독으로 나오면 문장 끝으로 보지 않는다
SOFT_AFTER = re.compile(r'(는데|은데|인데|고|서|면|니까|지만|가지고|해서|해도|면서|거나|든지|라든지|처럼)$')
SOFT_BEFORE = {'그리고', '근데', '그래서', '그러면', '그런데', '그다음에', '그다음', '왜냐하면', '그러니까', '물론', '그럼', '근데요'}


def bare(w):
    return re.sub(r'[^가-힣a-zA-Z0-9]', '', w)


def is_end(w):
    if w.rstrip().endswith(('?', '!')): return True
    b = bare(w)
    if w.rstrip().endswith('.'):
        # Whisper가 이음말 끝(~같고. ~해서.)에도 마침표를 찍는다 → "~고·~서·~면·~는데…"로 끝나면 마침표가 있어도 끝이 아니다
        return not SOFT_AFTER.search(b)
    if b.endswith('니까') and not b.endswith(('습니까', '입니까', '랍니까')): return False  # "~니까"는 이음말(그러니까·하니까)
    return len(b) >= 2 and b not in NOT_END and bool(END_RE.search(b))


def _len(ws):
    return len(' '.join(w for _, _, w in ws))


def _split(ws):
    """한 문장(단어 목록)을 MAX 이하 조각들로"""
    if _len(ws) <= MAX or len(ws) < 2: return [ws]
    best = None
    for i in range(1, len(ws)):
        L, R = _len(ws[:i]), _len(ws[i:])
        if L < MIN or R < MIN: continue
        soft = SOFT_AFTER.search(bare(ws[i - 1][2])) or bare(ws[i][2]) in SOFT_BEFORE or ws[i - 1][2].endswith(',')
        score = abs(L - R) - (12 if soft else 0) + (40 if L > MAX + 6 and R > MAX + 6 else 0)
        if bare(ws[i - 1][2]) in SOFT_BEFORE: score += 30  # "그리고·근데"가 줄 끝에 남지 않게(다음 말의 머리)
        if best is None or score < best[0]: best = (score, i)
    if best is None: return [ws]
    i = best[1]
    return _split(ws[:i]) + _split(ws[i:])


def sentences(words, breaks=()):
    """[(시작, 끝, 단어)] → [(조각 목록, 문장 끝으로 끝났나)]. 추임새는 뺀다.
    한 문장 안의 0.6초 넘는 쉼에서는 조각으로 나누되 같은 문장으로 묶어 둔다.
    breaks: 그 단어 앞에서 반드시 끊을 단어 번호(챕터 첫 문구, 크게 건너뛴 영상 컷) — 앞뒤를 다른 문장으로 본다."""
    out, cur, pieces = [], [], []
    keep = [k for k, w in enumerate(words) if bare(w[2]) and bare(w[2]) not in FILLERS]
    brk = set(breaks); words = [words[k] for k in keep]; hard = {i for i, k in enumerate(keep) if k in brk or (k - 1 in brk and k - 1 not in keep)}
    for i, w in enumerate(words):
        if i in hard and (cur or pieces):
            if cur: pieces.append(cur)
            out.append((pieces, False)); cur, pieces = [], []
        if cur and w[0] - cur[-1][1] > GAP:
            pieces.append(cur); cur = []
        cur.append(w)
        if is_end(w[2]):
            out.append((pieces + [cur], True)); cur, pieces = [], []
    if cur: pieces.append(cur)
    if pieces: out.append((pieces, False))
    return out


def segment(words, fix=None, breaks=()):
    """[(시작, 끝, 단어)] → [[시작, 끝, 글자, 완결문장여부]]"""
    lines = []  # [시작, 끝, 단어들, 완결 문장 한 줄인가, 문장 번호]
    sent_end = {}  # 문장 번호 → 문장 끝 단어로 끝났나
    for sid, (pieces, ended) in enumerate(sentences(words, breaks)):
        sent_end[sid] = ended
        parts = [q for p in pieces for q in _split(p)]
        for p in parts:
            lines.append([p[0][0], p[-1][1], p, ended and len(parts) == 1, sid])
    # 4-1. 줄 끝의 이음말("그리고·그래서…")은 다음 말의 머리다 → 다음 줄 앞으로 옮긴다(쉼 때문에 홀로 남은 경우 포함, 3초 이내)
    i = 0
    while i < len(lines) - 1:
        l, nx = lines[i], lines[i + 1]
        if l[2] and bare(l[2][-1][2]) in SOFT_BEFORE and nx[0] - l[2][-1][1] <= 3.0:
            w = l[2].pop(); nx[2].insert(0, w); nx[0] = w[0]; nx[4] = l[4] if not l[2] else nx[4]
            if l[2]: l[1] = l[2][-1][1]; l[3] = False
            else: lines.pop(i); continue
        i += 1
    # 옮길 곳이 없어(뒤에 챕터 영상·긴 쉼) 이음말만 홀로 남은 줄은 자막에서 뺀다(소리는 그대로)
    lines = [l for l in lines if not (len(l[2]) == 1 and bare(l[2][0][2]) in SOFT_BEFORE)]
    # 5. 짧은 줄 합치기: 같은 문장의 조각끼리(틈 1.2초 이하), 또는 완결 문장끼리(틈 1초 이하). 합쳐서 MAX 이하.
    short = lambda l: (l[1] - l[0] < 1.0 or _len(l[2]) <= MIN)
    def can(a, b):
        if _len(a[2] + b[2]) > MAX: return False
        if a[4] == b[4]: return b[0] - a[1] <= 1.2
        # 다른 문장끼리는 뒤 문장이 글자만 보고도 끝으로 보일 때만(마침표로만 끝난 "폴딩 토치." 같은 말을 붙이면 자막에선 문장 중간처럼 읽힌다 — 출고 검사와 같은 기준)
        return a[3] and b[3] and b[0] - a[1] <= 1.0 and is_end(bare(b[2][-1][2]))
    changed = True
    while changed:
        changed = False
        for i, l in enumerate(lines):
            if not short(l): continue
            for j in (i + 1, i - 1):
                if not (0 <= j < len(lines)): continue
                a, b = (l, lines[j]) if j > i else (lines[j], l)
                if can(a, b):
                    same = a[4] == b[4]
                    a[2] = a[2] + b[2]; a[1] = b[1]
                    # 같은 문장 조각끼리 합쳐 그 문장 전체가 한 줄이 되고, 그 문장이 문장 끝으로 끝났을 때만 완결 문장
                    a[3] = (a[3] and b[3]) if not same else (sent_end.get(a[4], False) and all(x[4] != a[4] for x in lines if x is not a and x is not b))
                    lines.remove(b); changed = True; break
            if changed: break
    out = []
    for a, b, ws, whole, _ in lines:
        t = ' '.join(w for _, _, w in ws)
        for k, v in (fix or {}).items(): t = t.replace(k, v)
        t = re.sub(r'(?<!\d)[.,]|[.,](?!\d)', '', t).strip()  # 마침표·쉼표는 빼되 숫자 사이(2.5kg, 52,000원)는 남긴다(2026-11-14: 52000원·25kg으로 바뀌던 버그)
        for k, v in (fix or {}).items():  # 쉼표·마침표가 끼어 못 지운 줄은 문장부호를 뺀 뒤 한 번 더(지우는 교정만 — 바꾸는 교정은 두 번 들어가면 안 됨)
            if not v: t = t.replace(k, v)
        t = t.strip()
        if t: out.append([a, b + 0.15, t, whole])
    for x, y in zip(out, out[1:]):
        if x[1] > y[0]: x[1] = y[0]
        if x[1] - x[0] < 0.6: x[1] = min(y[0], x[0] + 0.6)
    return [l for l in out if l[1] - l[0] >= 0.25]


def mid_sentence_breaks(text):
    """출고 검사용: 한 줄 안에서 문장이 끝난 뒤 다음 문장의 앞부분이 이어 붙어 있으면 그 위치(단어 번호) 목록.
    (끝난 뒤 남은 부분도 문장 끝으로 끝나면 = 완결 문장 둘을 합친 줄이라 괜찮다)"""
    ws = text.split(); bad = []
    for i, w in enumerate(ws[:-1]):
        if is_end(w) and not is_end(ws[-1]):
            bad.append(i)
    return bad


# 자막 숫자 표기(2026-11-09 프로젝터 리뷰: 나레이션 음성 대본 "십이 볼트·이천구백 엘이디 루멘·알이씨 칠공구"를 해설 자막에 그대로 넣어
# 사용자가 전부 12V·2900 루멘·Rec709로 고쳤다). 자막은 숫자·영문으로, 읽는 표기는 음성 대본에만 쓴다.
_NUM = '[일이삼사오육칠팔구]'
_BIG = '[십백천만]'
_UNIT_STRONG = '(?:볼트|퍼센트|프로|인치|미터|센티|밀리|루멘|와트|헤르츠|데시벨|킬로|그램|케이|대 ?일)'
_UNIT_ANY = '(?:' + _UNIT_STRONG[3:-1] + '|시간|분|초|년|원(?!목|래)|개|배|살)'  # '원목·원래'는 단위가 아니다(2026-11-14 스피커 리뷰 "일일이 원목" 오탐)
SPELLED_RE = re.compile(
    rf'(?<![가-힣0-9,.])(?:(?:{_NUM}?{_BIG}|{_NUM}(?= 점 )|{_NUM}(?:{_NUM})+)(?:{_NUM}|{_BIG}| 점 {_NUM})*\s?{_UNIT_ANY}'
    rf'|(?<![가-힣0-9,.]){_NUM}\s?{_UNIT_STRONG}'
    r'|엘이디|에이치디알|에이치디엠아이|알이씨|유에스비|디엘피|안시(?= ?기준| ?루멘))')


def spelled_numbers(text):
    """자막에 읽는 표기로 쓴 숫자·영문 약자 목록(없으면 []). 예: '십이 볼트', '이 점 육 미터', '엘이디'."""
    return [m.group(0) for m in SPELLED_RE.finditer(text)]
