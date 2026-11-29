"""cut-edit 스킬 공통 모듈: 설정 파일, 캡컷 프로젝트 읽기/쓰기, 백업, 검증.

캡컷 프로젝트(draft) 형식 요점은 references/capcut-format.md 참고.
"""
import copy, hashlib, json, os, platform, re, shutil, subprocess, sys, time, unicodedata, uuid

WIN = platform.system() == 'Windows'

# 캡컷 프로젝트 목록 파일(맥/윈도우). 맥은 웹 설치판과 앱스토어판(샌드박스 컨테이너) 위치가 다르다
_CC = ('CapCut', 'User Data', 'Projects', 'com.lveditor.draft')
_BASES = ([os.path.join(os.environ.get('LOCALAPPDATA', ''), *_CC)] if WIN else
          [os.path.join(os.path.expanduser('~/Movies'), *_CC),
           os.path.join(os.path.expanduser('~/Library/Containers/com.lemon.lvoverseas/Data/Movies'), *_CC)])
ROOT_META = next((os.path.join(b, 'root_meta_info.json') for b in _BASES if os.path.exists(os.path.join(b, 'root_meta_info.json'))),
                 os.path.join(_BASES[0], 'root_meta_info.json'))


def _drafts_root():
    """캡컷 프로젝트 저장 폴더: 목록 파일에서 가장 최근 프로젝트의 폴더(사용자 설정 위치)"""
    try:
        r = json.load(open(ROOT_META, encoding='utf-8'))
        for e in r.get('all_draft_store', []):
            if e.get('draft_root_path'):
                return e['draft_root_path']
        return r.get('root_path')
    except Exception:  # 목록 파일이 없으면 캡컷 기본 저장 폴더
        return os.path.dirname(ROOT_META)


# 시험할 때는 CUTEDIT_DRAFTS로 임시 폴더를 가리키고 CUTEDIT_TEST=1로 캡컷 실행 확인을 건너뛴다
DRAFTS = os.environ.get('CUTEDIT_DRAFTS') or _drafts_root()
US = 1_000_000


# ---------- 설정 ----------
def load_config(path=None):
    """작업 폴더의 cutedit.json. 경로는 상대경로면 설정 파일 기준으로 푼다."""
    path = path or os.environ.get('CUTEDIT_CONFIG') or 'cutedit.json'
    cfg = json.load(open(path, encoding='utf-8'))
    base = os.path.dirname(os.path.abspath(path))
    for k in ('video', 'mp3', 'srt', 'srt_corrected', 'work_dir'):
        if cfg.get(k) and not os.path.isabs(cfg[k]):
            cfg[k] = os.path.join(base, cfg[k])
    cfg.setdefault('work_dir', base)
    cfg['_path'] = os.path.abspath(path)
    sp = os.path.join(cfg['work_dir'], STATE)
    if os.path.exists(sp):  # 스크립트가 계산해 둔 값(asr_offset 등). 사용자가 쓴 cutedit.json은 건드리지 않는다
        cfg.update(json.load(open(sp, encoding='utf-8')))
    return cfg


STATE = '.cutedit_state.json'


def save_state(cfg, **kv):
    """스크립트가 계산한 값을 work_dir/.cutedit_state.json에 남긴다(load_config가 읽어 cfg에 합친다)."""
    sp = os.path.join(cfg['work_dir'], STATE)
    st = json.load(open(sp, encoding='utf-8')) if os.path.exists(sp) else {}
    st.update(kv)
    with open(sp, 'w', encoding='utf-8') as f:
        json.dump(st, f, ensure_ascii=False, indent=1)


def nfc(s):
    return unicodedata.normalize('NFC', s)


def fmt(us):
    us = int(us); return f"{us // 60_000_000}:{us / US % 60:05.2f}"


def uid():
    return str(uuid.uuid4()).upper()


# ---------- 캡컷 프로젝트 ----------
def capcut_running():
    if WIN:
        # tasklist 출력은 시스템 코드페이지(한글 윈도우는 cp949)라 utf-8로 읽으면 깨진다 → 바이트로 받아 영문 실행 파일 이름만 찾는다
        out = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq CapCut.exe'], capture_output=True).stdout or b''
        return b'capcut.exe' in out.lower()
    return subprocess.run(['pgrep', '-x', 'CapCut'], capture_output=True).returncode == 0


def require_closed():
    if os.environ.get('CUTEDIT_TEST') != '1' and capcut_running():
        sys.exit('캡컷이 실행 중입니다. 작업을 저장하고 캡컷을 완전히 종료(맥 ⌘Q / 윈도우 작업 표시줄 아이콘 오른쪽 클릭 → 창 닫기)한 뒤 다시 실행하세요.')


def project_dir(name):
    return os.path.join(DRAFTS, name)


# 직접 확인한 캡컷 데스크탑 버전(맥 9.5~9.8 베타, 윈도우 9.8.0). 다른 버전은 경고만 하고 진행한다
TESTED_VERSIONS = ('9.5.', '9.6.', '9.7.', '9.8.')
_warned = set()


def load_draft(path):
    """draft_content.json 읽기. 암호화된 형식(일부 캡컷 버전)이면 고치지 않고 멈춘다."""
    try:
        with open(path, encoding='utf-8') as f:
            d = json.load(f)
    except FileNotFoundError:
        sys.exit(f'캡컷 프로젝트 파일이 없습니다: {path}')
    except (UnicodeDecodeError, json.JSONDecodeError):
        sys.exit(f'캡컷 프로젝트 파일을 읽을 수 없습니다(암호화된 형식일 수 있음): {path}\n'
                 '이 캡컷 버전에서는 프로젝트를 만들거나 고칠 수 없습니다. 컷 목록과 자막(SRT)만 넘겨 주세요.')
    if not isinstance(d, dict) or 'tracks' not in d or 'materials' not in d:
        sys.exit(f'알 수 없는 캡컷 프로젝트 형식입니다(tracks·materials 없음): {path}')
    return d


def draft_version(d):
    """프로젝트를 마지막으로 저장한 캡컷 버전. 처음 만든 버전과 다를 수 있다."""
    return (d.get('last_modified_platform') or {}).get('app_version') or (d.get('platform') or {}).get('app_version') or ''


def check_version(d, name=''):
    v = draft_version(d)
    if v and not v.startswith(TESTED_VERSIONS) and v not in _warned:
        _warned.add(v)
        print(f'⚠️ 확인되지 않은 캡컷 버전 {v}({name}). 확인된 버전: 9.5~9.8. 만든 프로젝트를 캡컷에서 열어 확인한 뒤 계속하세요.', file=sys.stderr)
    return v


class Project:
    """캡컷 프로젝트 하나. 수정은 반드시 require_closed() → backup() → save() 순서로."""

    def __init__(self, name):
        self.name, self.dir = name, project_dir(name)
        self.tid = json.load(open(os.path.join(self.dir, 'Timelines', 'project.json'), encoding='utf-8'))['main_timeline_id']
        self.d = load_draft(os.path.join(self.dir, 'draft_content.json'))
        check_version(self.d, name)
        self.mats = self.d['materials']

    # 조회
    def by_id(self):
        return {x['id']: (k, x) for k, v in self.mats.items() if isinstance(v, list) for x in v if isinstance(x, dict) and 'id' in x}

    def track(self, kind, nth=0, name=None):
        ts = [t for t in self.d['tracks'] if t['type'] == kind and (name is None or t.get('name') == name)]
        return ts[nth] if len(ts) > nth else None

    def main_video(self):
        return self.track('video')

    def main_subs(self):  # 본 자막 = 조각이 가장 많은 글자 트랙
        ts = [t for t in self.d['tracks'] if t['type'] == 'text']
        return max(ts, key=lambda t: len(t['segments'])) if ts else None

    def text_of(self, seg):
        m = next(x for x in self.mats['texts'] if x['id'] == seg['material_id'])
        return json.loads(m['content'])['text']

    def source_to_timeline(self, src_us):
        """원본 영상 시각 → 편집본 시각 (배속 조각 제외). 컷 안이면 None"""
        for s in self.main_video()['segments']:
            a, dur = s['source_timerange']['start'], s['source_timerange']['duration']
            if a <= src_us < a + dur and s.get('speed', 1.0) == 1.0:
                return s['target_timerange']['start'] + (src_us - a)
        return None

    def timeline_to_source(self, t_us):
        for s in self.main_video()['segments']:
            a = s['target_timerange']['start']
            if a <= t_us < a + s['target_timerange']['duration']:
                return s['source_timerange']['start'] + (t_us - a) * s.get('speed', 1.0)
        return None

    def clone_refs(self, seg, skip=('transitions',)):
        bi, out = self.by_id(), []
        for r in seg['extra_material_refs']:
            if r not in bi or bi[r][0] in skip:
                continue
            k, x = bi[r]; x = copy.deepcopy(x); x['id'] = uid()
            if k == 'material_animations':
                x['animations'] = []  # 틀 클립의 인·아웃 애니메이션(페이드 아웃 등)을 복사하지 않는다 — 긴 클립 중간이 어두워졌다(2026-11-06)
            self.mats[k].append(x); out.append(x['id'])
        return out

    def drop_unused(self, ids):
        used = {r for t in self.d['tracks'] for s in t['segments'] for r in [s['material_id'], *s['extra_material_refs']]}
        for k, v in self.mats.items():
            if isinstance(v, list):
                self.mats[k] = [x for x in v if not (isinstance(x, dict) and x.get('id') in ids and x['id'] not in used)]

    # 저장
    def backup(self, label, work_dir):
        dst = os.path.join(work_dir, '캡컷백업', time.strftime(f'{self.name}_{label}_%Y%m%d_%H%M%S'))
        shutil.copytree(self.dir, dst)
        return dst

    def save(self):
        for p in [os.path.join(self.dir, 'draft_content.json'), os.path.join(self.dir, 'Timelines', self.tid, 'draft_content.json')]:
            if os.path.exists(os.path.dirname(p)):
                with open(p, 'w', encoding='utf-8') as f:
                    json.dump(self.d, f, ensure_ascii=False, separators=(',', ':'))
                if sys.platform == 'darwin':
                    # 맥 캡컷(9.7)은 draft_info.json을 읽는다(없으면 프로젝트를 눌러도 반응이 없다, 2026-11-14 확인).
                    # 틀 프로젝트에서 복사된 옛 draft_info.json이 남아 있으면 옛 내용이 열리므로 항상 같은 내용으로 덮어쓴다.
                    d_ = os.path.dirname(p)
                    for nm in ('draft_info.json', 'draft_info.json.bak'):
                        with open(os.path.join(d_, nm), 'w', encoding='utf-8') as f:
                            json.dump(self.d, f, ensure_ascii=False, separators=(',', ':'))
        clean_caches(self.dir, self.tid)
        mark_pending(self.name)


# ---------- 출고 검사 대기 목록(Stop 훅 hook_release_gate.py가 읽는다) ----------
GATE = os.path.join(os.path.expanduser('~'), '.claude', 'cutedit_state', 'release_pending.json')


def _gate_load():
    try: return json.load(open(GATE, encoding='utf-8'))
    except Exception: return {}


def mark_pending(name):
    """프로젝트를 바꾸면 '출고 검사 대기'로 올린다. release_check.py 합격이 내려 준다."""
    if os.environ.get('CUTEDIT_TEST') == '1': return
    g = _gate_load(); g[name] = {'saved': time.time(), 'work': os.getcwd()}
    os.makedirs(os.path.dirname(GATE), exist_ok=True)
    json.dump(g, open(GATE, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


def clear_pending(name):
    g = _gate_load()
    if g.pop(name, None) is not None:
        json.dump(g, open(GATE, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


def clean_caches(pdir, tid):
    """캡컷이 저장해 둔 사본·캐시·잠금 파일. 내용이 바뀌면 옛 상태로 되돌리거나 로딩이 멈출 수 있어 지운다."""
    for rel in ['.locked', 'draft.extra', 'draft_content.json.bak', 'template-2.tmp', 'Timelines/project.json.bak',
                f'Timelines/{tid}/draft.extra', f'Timelines/{tid}/draft_content.json.bak', f'Timelines/{tid}/template-2.tmp',
                f'Timelines/{tid}/attachment/patch/mini_draft.json',
                f'Timelines/{tid}/common_attachment/attachment_id_mapping.json']:
        p = os.path.join(pdir, rel)
        if os.path.exists(p):
            os.remove(p)


def validate(d):
    """참조 누락·같은 트랙 겹침·길이 초과를 찾는다. 영상 재료 id 중복은 캡컷 정상 형식이라 무시."""
    ids = {x['id'] for v in d['materials'].values() if isinstance(v, list) for x in v if isinstance(x, dict) and 'id' in x}
    errs = []
    for i, t in enumerate(d['tracks']):
        prev = 0
        for s in sorted(t['segments'], key=lambda s: s['target_timerange']['start']):
            for r in [s['material_id'], *s['extra_material_refs']]:
                if r not in ids:
                    errs.append(f'트랙{i} 참조 누락')
            a = s['target_timerange']['start']
            if a < prev - 1000:
                errs.append(f'트랙{i}({t["type"]}) {fmt(a)} 겹침')
            prev = a + s['target_timerange']['duration']
    return errs


# ---------- 글자 ----------
def u16(s):
    return len(s.encode('utf-16-le')) // 2


def safe_text(text):
    """캡컷 글자에 넣기 전 정리. "%"는 내보내기가 멈춘 적이 있어(원인 미확정) 글자로 바꾼다."""
    return re.sub(r'\s*%', ' percent' if text.isascii() else '퍼센트', text)


def set_text(m, text, keep_style=True):
    """글자 재료의 문구만 바꾼다(첫 스타일을 전체 범위로). 사용자 꾸밈은 유지."""
    text = safe_text(text)
    for key in ('content', 'base_content'):
        if m.get(key):
            c = json.loads(m[key]); st = c['styles'][0]; st['range'] = [0, u16(text)]
            c.update(text=text, styles=[st]); m[key] = json.dumps(c, ensure_ascii=False, separators=(',', ':'))
    m['recognize_text'] = text
    m['words'] = {'start_time': [], 'end_time': [], 'text': []}


# ---------- 기타 ----------
def proxy_name(path):
    """캡컷 720p 변환본(agencycache) 이름 = md5(NFC 경로)_1280_720"""
    return hashlib.md5(nfc(path).encode()).hexdigest() + '_1280_720'


def read_srt(p):
    def ts(s):
        h, m, r = s.strip().split(':'); sec, ms = r.split(',')
        return int(h) * 3600 + int(m) * 60 + int(sec) + int(ms) / 1000
    out = []
    for b in open(p, encoding='utf-8-sig').read().strip().split('\n\n'):
        L = b.strip().split('\n')
        if len(L) >= 3 and '-->' in L[1]:
            a, c = L[1].split(' --> '); out.append((ts(a), ts(c), ' '.join(L[2:])))
    return out


def write_srt(p, items):
    def f(t):
        ms = int(round(t * 1000)); h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
        return f"{h:02}:{m:02}:{s:02},{ms:03}"
    with open(p, 'w', encoding='utf-8') as fh:
        for i, (a, b, t) in enumerate(items, 1):
            fh.write(f"{i}\n{f(a)} --> {f(b)}\n{t}\n\n")


def plan_expect(clips, t_us):
    """편집 계획(clips)에서 편집 시각 t_us(마이크로초)가 속한 클립과, 그 시각의 원본 위치(초)를 돌려준다(클립을 잘라 조각이 늘어도 맞음)."""
    pos = 0.0; t = t_us / 1e6
    for c in clips:
        L = (c['out'] - c['in']) / (c.get('speed', 1.0) or 1.0)
        if pos - 0.02 <= t < pos + L - 0.02:
            return c, c['in'] + (t - pos) * (c.get('speed', 1.0) or 1.0)
        pos += L
    return None, None
