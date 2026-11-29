#!/usr/bin/env python3
"""강의 키트 설치·점검·제거 (윈도우 + 맥). 관리자 권한 없이 내 계정 폴더에만 설치하고, 이미 있는 것은 건드리지 않는다.

  python setup.py --check        점검만: 무엇이 있고 무엇을 설치할지 보여 준다(아무것도 바꾸지 않음)
  python setup.py --yes          빠진 것 설치(이미 동의를 받은 뒤 클로드가 쓰는 방식)
  python setup.py                빠진 것 설치(시작 전에 한 번 묻는다)
  python setup.py --test         설치 뒤 시험(리모션 그림 1장 렌더, 받아쓰기·무음 분석 실행)
  python setup.py --uninstall    이 키트가 설치한 것만 지운다(~/remotion-cards의 내 작업물은 남긴다)
  python setup.py --no-whisper   받아쓰기(약 600MB~1.3GB) 빼고 설치

맥은 먼저 install/mac.sh, 윈도우는 install/windows.ps1이 파이썬·ffmpeg 같은 기본 도구를 준비한 뒤 이 파일을 실행한다.
"""
import datetime, filecmp, hashlib, io,json, os, platform, re, shutil, subprocess, sys, sysconfig, tarfile, tempfile, urllib.request, zipfile

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SANDBOX = os.environ.get('CAPCUT_KIT_SANDBOX')  # 강사 시험용: 가짜 홈 폴더에 설치(명령 경로·캡컷은 건드리지 않음)
if SANDBOX:
    os.environ['HOME'] = os.environ['USERPROFILE'] = SANDBOX
    os.environ['LOCALAPPDATA'] = os.path.join(SANDBOX, 'AppData', 'Local')
HOME = os.path.expanduser('~')
CLAUDE = os.path.join(HOME, '.claude')
LOCAL = os.path.join(HOME, '.local')
BIN = os.path.join(LOCAL, 'bin')
LIB = os.path.join(CLAUDE, 'skill-library')
RC = os.path.join(HOME, 'remotion-cards')
STATE_DIR = os.path.join(HOME, '.claude-capcut-kit')
STATE = os.path.join(STATE_DIR, 'state.json')
WIN, MAC = platform.system() == 'Windows', platform.system() == 'Darwin'
ARM = platform.machine().lower() in ('arm64', 'aarch64')
NO_AE = MAC and not ARM  # 인텔 맥: Auto-Editor를 설치하지 않는다
A = sys.argv[1:]
CHECK, YES, UNINSTALL, TEST = '--check' in A, '--yes' in A, '--uninstall' in A, '--test' in A
VERSION = open(os.path.join(KIT, 'VERSION'), encoding='utf-8').read().strip() if os.path.exists(os.path.join(KIT, 'VERSION')) else 'dev'

# ── 고정 버전(강의 때와 같은 화면이 나오게). 바꿀 때는 강사가 시험한 뒤 바꾼다.
PIP = ['auto-editor==31.11.0', 'yt-dlp', 'pillow']
WHISPER_WIN_BUILD = 'b5454'
WHISPER_TAG = 'v1.9.5'
MODEL = ('ggml-large-v3-turbo-q5_0.bin', 'e050f7970618a659205450ad97eb95a18d69c9ee')
VAD = ('ggml-silero-v5.1.2.bin', 'https://huggingface.co/ggml-org/whisper-vad/resolve/main/ggml-silero-v5.1.2.bin')
VIDEO2X = 'https://github.com/k4yt3x/video2x/releases/download/6.4.0/video2x-windows-amd64.zip'
# 도구함 외부 스킬: (저장소, 커밋, [(저장소 안 경로, 도구함 안 경로)])
LIBRARY = [
    ('remotion-dev/skills', 'a3f4098a2afd0e13f6a6f8c8760e275f75457ea9',
     [(f'skills/remotion-{n}', f'remotion/remotion-{n}') for n in
      ('best-practices', 'captions', 'create', 'docs', 'elements', 'interactivity', 'license', 'maps', 'markup', 'multimedia', 'render', 'studio', 'upgrade')]),
    ('CloudAI-X/threejs-skills', '0e181866f095b5f06d005133876e926515390d95',
     [(f'skills/threejs-{n}', f'threejs/threejs-{n}') for n in
      ('animation', 'asset-pipeline', 'fundamentals', 'geometry', 'interaction', 'lighting', 'loaders', 'materials', 'performance', 'postprocessing',
       'react-three-fiber', 'shaders', 'textures')]),
    ('iart-ai/tiktok-video-skills', '88e7152fc2710fa16852d013959cfd988a8adc8b',
     [('skills/caption-animation', 'motion/caption-animation'), ('skills/short-form-video', 'motion/short-form-video')]),
    ('iart-ai/youtube-video-skills', '7838388571a3a6301bf5633e91941f9dfed0abfd', [('skills/youtube-intro-outro', 'motion/youtube-intro-outro')]),
    ('iart-ai/kinetic-typography-skills', '2b79c81230c6647a344844f9ed53b6fa07f3f1f9', [('skills/kinetic-typography', 'motion/kinetic-typography')]),
    ('iart-ai/lower-thirds-skills', '58d3623da95a2c97a4890a2d3f6d9d67e040b3d7', [('skills/lower-thirds', 'motion/lower-thirds')]),
    ('iart-ai/b-roll-skills', 'bcd56742a8a99edaa699a6f7bc5a45922a8ec567', [('skills/talking-head-b-roll', 'motion/talking-head-b-roll')]),
    ('kajisho5/ffmpeg-skill', 'e23da0c53ff964fe4266346f88d6f70a732a52b5',
     [(p, f'ffmpeg/ffmpeg-skill/{p}') for p in ('SKILL.md', 'LICENSE', 'docs', 'mcp', 'package.json', 'references', 'scripts', 'templates')]),
]
KIT_SKILLS = ['cut-edit', 'final-check', 'reference-video', 'brand-set']
KEEP_ON_UPDATE = ('learning', 'profiles')  # 업데이트해도 내 학습기록·기준 숫자는 남긴다
MARK_A, MARK_B = '<!-- claude-capcut-kit:start -->', '<!-- claude-capcut-kit:end -->'

rows = []


def say(*a):
    print(*a, flush=True)


def report(name, ok, note=''):
    rows.append((name, ok, note)); say(f"{'✅' if ok else ('⏭️ ' if ok is None else '❌')} {name}  {note}")


def run(cmd, **kw):
    say('   $', ' '.join(cmd) if isinstance(cmd, list) else cmd)
    return subprocess.run(cmd, check=True, **kw)


def fetch(url, dst=None):
    say('   내려받는 중:', url)
    req = urllib.request.Request(url, headers={'User-Agent': 'claude-capcut-kit'})
    data = urllib.request.urlopen(req, timeout=600).read()
    if dst:
        open(dst, 'wb').write(data)
    return data


def rmtree(p):
    """읽기 전용 파일(git 저장소 안 파일 등)도 지운다."""
    import stat
    def onerr(fn, path, *_):
        os.chmod(path, stat.S_IWRITE); fn(path)
    if os.path.isdir(p):
        shutil.rmtree(p, onerror=onerr) if sys.version_info < (3, 12) else shutil.rmtree(p, onexc=onerr)


def load_state():
    try:
        return json.load(open(STATE, encoding='utf-8'))
    except Exception:
        return {'installed': {}}


def save_state(st):
    os.makedirs(STATE_DIR, exist_ok=True)
    st['version'] = VERSION; st['updated'] = datetime.datetime.now().isoformat(timespec='seconds')
    json.dump(st, open(STATE, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


ST = load_state()


def mark(key, value=True):
    ST['installed'][key] = value; save_state(ST)


def same_as_kit(name):
    """설치된 스킬의 SKILL.md가 키트에 든 것과 같은가(줄바꿈 차이는 무시)."""
    a = os.path.join(CLAUDE, 'skills', name, 'SKILL.md')
    b = os.path.join(KIT, 'kit', 'skills', name, 'SKILL.md')
    if not (os.path.exists(a) and os.path.exists(b)):
        return False
    read = lambda p: open(p, 'rb').read().replace(b'\r\n', b'\n')
    return read(a) == read(b)


def fix_old_skill_record():
    """1.0.0 첫 공개판은 건드리지 않은 같은 이름 스킬도 설치 목록에 올렸다(제거하면 내 스킬이 지워짐).
    skill_versions가 없는 옛 기록은 내용이 키트 것과 같은 스킬만 키트가 설치한 것으로 인정한다."""
    inst = ST['installed']
    if 'skills' not in inst or 'skill_versions' in inst:
        return
    ours = [n for n in inst['skills'] if same_as_kit(n)]
    for n in inst['skills']:
        p = os.path.join(CLAUDE, 'skills', n)
        if n not in ours and os.path.exists(p):
            say(f'   ⚠ 옛 설치 기록 정리: 키트 것과 내용이 달라 내 스킬로 보고 남겨 둠: {p}')
    inst['skills'] = ours
    inst['skill_versions'] = {n: ST.get('version') for n in ours}  # 파일에는 다음 저장 때 반영(점검 모드는 저장 안 함)


fix_old_skill_record()


def cutedit_is_ours():
    """cut-edit 스킬이 키트 것인가. 점검 때는 설치한 뒤 키트 것이 되는지를 본다."""
    if 'cut-edit' in ST['installed'].get('skills', []):
        return True
    return CHECK and ('--replace-skills' in A or not os.path.exists(os.path.join(CLAUDE, 'skills', 'cut-edit')))


def which(cmd):
    return shutil.which(cmd) or (os.path.exists(os.path.join(BIN, cmd + ('.exe' if WIN else ''))) and os.path.join(BIN, cmd + ('.exe' if WIN else '')))


def user_scripts():
    if hasattr(sysconfig, 'get_preferred_scheme'):
        scheme = sysconfig.get_preferred_scheme('user')
    else:
        scheme = 'nt_user' if WIN else ('osx_framework_user' if MAC and getattr(sys, '_framework', None) else 'posix_user')
    return sysconfig.get_path('scripts', scheme)


def node_dir():
    return os.path.join(LOCAL, 'node') if WIN else os.path.join(LOCAL, 'node', 'bin')


def env_with_tools():
    extra = [node_dir(), BIN, user_scripts()] + ([os.path.join(os.environ.get('LOCALAPPDATA', ''), 'video2x')] if WIN else [])
    return dict(os.environ, PATH=os.pathsep.join(extra + [os.environ.get('PATH', '')]))


# ── 1. ffmpeg (기본 도구 준비 스크립트가 설치. 여기서는 확인만)
def ffmpeg():
    ok = bool(shutil.which('ffmpeg') and shutil.which('ffprobe'))
    report('ffmpeg', ok, '' if ok else '없음 — 윈도우는 install/windows.ps1, 맥은 install/mac.sh를 먼저 실행')


# ── 2. Node.js (공식 LTS를 내 계정 폴더에, 체크섬 확인)
def node():
    exe = os.path.join(LOCAL, 'node', 'node.exe' if WIN else 'bin/node')
    if os.path.exists(exe) or shutil.which('node'):
        return report('Node.js', True, exe if os.path.exists(exe) else shutil.which('node'))
    if CHECK:
        return report('Node.js', False, '설치 예정(약 30MB, ~/.local/node)')
    idx = json.loads(fetch('https://nodejs.org/dist/index.json'))
    v = next(r['version'] for r in idx if r['lts'] and r['version'].startswith('v22.'))
    name = f"node-{v}-{'win' if WIN else 'darwin'}-{'arm64' if ARM else 'x64'}.{'zip' if WIN else 'tar.gz'}"
    data = fetch(f'https://nodejs.org/dist/{v}/{name}')
    sums = fetch(f'https://nodejs.org/dist/{v}/SHASUMS256.txt').decode()
    want = next(l.split()[0] for l in sums.splitlines() if l.endswith(name))
    if hashlib.sha256(data).hexdigest() != want:
        sys.exit('Node.js 파일 검증 실패 — 중단(다시 실행해 주세요)')
    os.makedirs(LOCAL, exist_ok=True)
    tmp = tempfile.mkdtemp(dir=LOCAL)
    (zipfile.ZipFile(io.BytesIO(data)) if WIN else tarfile.open(fileobj=io.BytesIO(data))).extractall(tmp)
    if os.path.exists(os.path.join(LOCAL, 'node')):
        shutil.rmtree(os.path.join(LOCAL, 'node'))
    os.rename(os.path.join(tmp, os.listdir(tmp)[0]), os.path.join(LOCAL, 'node')); shutil.rmtree(tmp)
    mark('node', os.path.join(LOCAL, 'node'))
    report('Node.js', True, f'{v} → ~/.local/node')


# ── 3. 파이썬 도구 (auto-editor·yt-dlp·pillow) — 내 계정에만. 하나가 실패해도 나머지는 설치한다
def pip_version(name):
    r = subprocess.run([sys.executable, '-m', 'pip', 'show', name], capture_output=True, text=True)
    have = re.search(r'^Version: (.+)$', r.stdout, re.M)
    return have.group(1).strip() if have else None


def pip_tools():
    names, missing = [], []
    for spec in PIP:
        name = re.split(r'[=<>]', spec)[0]
        have = pip_version(name)
        if name == 'auto-editor' and NO_AE:  # 고정 버전에 인텔 맥용 파일이 없다
            report('Auto-Editor', True if have else None, have or '인텔 맥용 설치 파일이 없어 건너뜀')
            continue
        names.append({'auto-editor': 'Auto-Editor', 'pillow': 'Pillow'}.get(name, name))
        want = spec.split('==')[1] if '==' in spec else None
        if not have or (want and have != want):
            missing.append((name, spec, have is None))
    label = '·'.join(names)
    if not missing:
        return report(label, True)
    if CHECK:
        return report(label, False, '설치 예정: ' + ', '.join(spec for _, spec, _ in missing))
    failed = []
    for name, spec, new in missing:
        cmd = [sys.executable, '-m', 'pip', 'install', '--user', '--upgrade', spec]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode and 'externally-managed' in (r.stderr + r.stdout):
            r = subprocess.run(cmd + ['--break-system-packages'], capture_output=True, text=True)
        if r.returncode:
            failed.append(f'{spec}: {(r.stderr or r.stdout).strip()[-200:]}')
        elif new:  # 원래 없던 것만 적는다(제거할 때 내가 쓰던 것은 지우지 않음)
            mark('pip', sorted(set(ST['installed'].get('pip', []) + [name])))
    if failed:
        return report(label, False, '설치 실패 — ' + ' / '.join(failed))
    report(label, True, '→ ' + user_scripts())


# ── 4. Whisper 받아쓰기 (whisper.cpp + 한국어 잘 되는 large-v3-turbo 모델)
def whisper():
    exe = os.path.join(BIN, 'whisper-cli.exe' if WIN else 'whisper-cli')
    model = os.path.join(HOME, 'whisper-models', MODEL[0])
    ok_exe, ok_model = os.path.exists(exe), os.path.exists(model)
    if ok_exe and ok_model:
        return report('Whisper 받아쓰기', True, exe)
    if CHECK:
        return report('Whisper 받아쓰기', False, '설치 예정(' + ' + '.join(x for x in ('프로그램' if not ok_exe else '', '모델 약 550MB' if not ok_model else '') if x) + ')')
    os.makedirs(BIN, exist_ok=True)
    if not ok_exe:
        if WIN:
            cuda = bool(shutil.which('nvidia-smi'))
            asset = 'whisper-bin-win-cuda-12.4.0-x64.zip' if cuda else 'whisper-bin-x64.zip'
            say('   그래픽카드:', '엔비디아 → 빠른 CUDA 버전(약 700MB)' if cuda else '엔비디아 없음 → CPU 버전')
            z = zipfile.ZipFile(io.BytesIO(fetch(f'https://github.com/ggml-org/whisper.cpp/releases/download/{WHISPER_WIN_BUILD}/{asset}')))
            d = os.path.join(LOCAL, 'whisper'); z.extractall(d)
            cli = next(os.path.join(r, f) for r, _, fs in os.walk(d) for f in fs if f.lower() == 'whisper-cli.exe')
            for f in os.listdir(os.path.dirname(cli)):
                shutil.copy(os.path.join(os.path.dirname(cli), f), BIN)
            mark('whisper_dir', d)
        else:  # 맥: 공식 소스를 빌드(2~5분). 애플 실리콘은 Metal 가속
            if not shutil.which('cmake'):
                if shutil.which('brew'):
                    run(['brew', 'install', 'cmake'])
                else:
                    run([sys.executable, '-m', 'pip', 'install', '--user', 'cmake'])
            cmake = shutil.which('cmake') or os.path.join(user_scripts(), 'cmake')
            src = os.path.join(LOCAL, 'src', 'whisper.cpp')
            if not os.path.exists(src):
                run(['git', 'clone', '--quiet', '--depth', '1', '--branch', WHISPER_TAG, 'https://github.com/ggml-org/whisper.cpp.git', src])
            run([cmake, '-B', 'build', '-DCMAKE_BUILD_TYPE=Release', '-DGGML_OPENMP=OFF', f"-DGGML_METAL={'ON' if ARM else 'OFF'}",
                 '-DWHISPER_SDL2=OFF', '-DBUILD_SHARED_LIBS=OFF'], cwd=src)
            run([cmake, '--build', 'build', '-j', '4', '--config', 'Release', '--target', 'whisper-cli'], cwd=src)
            shutil.copy(os.path.join(src, 'build', 'bin', 'whisper-cli'), exe)
            mark('whisper_src', src)
        mark('whisper_exe', exe)
    if not ok_model:
        os.makedirs(os.path.dirname(model), exist_ok=True)
        data = fetch(f'https://huggingface.co/ggerganov/whisper.cpp/resolve/main/{MODEL[0]}')
        if hashlib.sha1(data).hexdigest() != MODEL[1]:
            sys.exit('받아쓰기 모델 파일 검증 실패 — 중단(다시 실행해 주세요)')
        open(model, 'wb').write(data)
        mark('whisper_models', os.path.dirname(model))
    vad = os.path.join(HOME, 'whisper-models', VAD[0])
    if not os.path.exists(vad):
        fetch(VAD[1], vad)
    report('Whisper 받아쓰기', True, exe)


# ── 5. Video2X (윈도우만. 맥은 공식판 없음)
def video2x():
    if not WIN:
        return report('Video2X 화질 올리기', None, '맥은 공식판이 없어 건너뜀')
    d = os.path.join(os.environ['LOCALAPPDATA'], 'video2x')
    if os.path.exists(os.path.join(d, 'video2x.exe')):
        return report('Video2X 화질 올리기', True, d)
    if CHECK:
        return report('Video2X 화질 올리기', False, '설치 예정(약 200MB)')
    z = zipfile.ZipFile(io.BytesIO(fetch(VIDEO2X))); os.makedirs(d, exist_ok=True); z.extractall(d)
    mark('video2x', d)
    report('Video2X 화질 올리기', True, d)


# ── 6. 명령 경로(PATH) 등록 — 새로 연 터미널부터 적용
def path_entries():
    if SANDBOX:
        return report('명령 경로(PATH)', None, '시험 모드라 건너뜀')
    want = [BIN, node_dir(), user_scripts()] + ([os.path.join(os.environ.get('LOCALAPPDATA', ''), 'video2x')] if WIN else [])
    if WIN:
        import winreg
        k = winreg.OpenKey(winreg.HKEY_CURRENT_USER, 'Environment', 0, winreg.KEY_READ | winreg.KEY_WRITE)
        try:
            cur, typ = winreg.QueryValueEx(k, 'Path')
        except FileNotFoundError:
            cur, typ = '', winreg.REG_EXPAND_SZ
        parts = [p for p in cur.split(';') if p]
        add = [w for w in want if w not in parts]
        if not add:
            return report('명령 경로(PATH)', True)
        if CHECK:
            return report('명령 경로(PATH)', False, '추가 예정: ' + '; '.join(add))
        winreg.SetValueEx(k, 'Path', 0, typ, ';'.join(parts + add))
        import ctypes
        ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x1A, 0, 'Environment', 2, 2000, None)
        mark('path', ST['installed'].get('path', []) + add)
    else:
        prof = os.path.join(HOME, '.zprofile')
        text = open(prof, encoding='utf-8').read() if os.path.exists(prof) else ''
        if MARK_A in text:
            return report('명령 경로(PATH)', True)
        if CHECK:
            return report('명령 경로(PATH)', False, '~/.zprofile에 추가 예정')
        with open(prof, 'a', encoding='utf-8') as f:
            f.write(f'\n# {MARK_A}\nexport PATH="' + ':'.join(want) + f':$PATH"\n# {MARK_B}\n')
        mark('path', prof)
    report('명령 경로(PATH)', True, '새로 연 터미널·클로드 앱을 다시 켜면 적용')


# ── 7. 키트 스킬 4개 (업데이트 때 내 학습기록·기준 숫자는 남김)
def kit_skills():
    inst = ST['installed']
    owned = set(inst.get('skills', []))  # 키트가 설치한 스킬
    vers = dict(inst.get('skill_versions', {}))  # 스킬마다 마지막으로 복사를 끝낸 키트 버전
    path = lambda n: os.path.join(CLAUDE, 'skills', n)
    todo = [n for n in KIT_SKILLS if n not in owned or vers.get(n) != VERSION
            or not os.path.exists(os.path.join(path(n), 'SKILL.md'))]
    if not todo:
        return report('키트 스킬 4개', True, ', '.join(KIT_SKILLS))
    foreign = [n for n in todo if n not in owned and os.path.exists(path(n))]  # 키트가 깔지 않은 같은 이름 스킬
    skipped = [] if '--replace-skills' in A else foreign
    todo = [n for n in todo if n not in skipped]
    for n in skipped:
        say(f'   ⚠ 같은 이름의 스킬이 이미 있어 건드리지 않음: {path(n)} (바꾸려면 --replace-skills, 기존 것은 백업 폴더로 옮김)')
    if CHECK:
        note = (['설치/업데이트 예정: ' + ', '.join(todo)] if todo else []) + ([f'건너뜀: {", ".join(skipped)}'] if skipped else [])
        return report('키트 스킬 4개', False, ' / '.join(note))
    stamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    for n in todo:
        src, dst = os.path.join(KIT, 'kit', 'skills', n), path(n)
        if n in foreign:
            bk = os.path.join(CLAUDE, 'skills-backup', f'{n}_{stamp}'); os.makedirs(os.path.dirname(bk), exist_ok=True)
            shutil.move(dst, bk); say(f'   같은 이름 스킬을 옮겨 둠: {bk}')
        owned.add(n); inst['skill_versions'] = vers; mark('skills', sorted(owned))  # 복사가 끊겨도 다음 실행에서 이어 설치
        old, saved = os.path.join(CLAUDE, 'skills-backup', f'{n}_update_{stamp}'), []  # 덮어쓰기 전 내용(내가 고친 것 포함)
        for root, _, files in os.walk(src):
            rel = os.path.relpath(root, src)
            top = rel.split(os.sep)[0]
            for fn in files:
                d = os.path.join(dst, rel, fn)
                if top in KEEP_ON_UPDATE and os.path.exists(d):
                    continue
                s = os.path.join(root, fn)
                if os.path.isfile(d) and not filecmp.cmp(s, d, shallow=False):
                    r = os.path.relpath(d, dst)
                    b = os.path.join(old, r); os.makedirs(os.path.dirname(b), exist_ok=True)
                    shutil.copy2(d, b); saved.append(r)
                os.makedirs(os.path.dirname(d), exist_ok=True); shutil.copy2(s, d)
        if saved:
            say(f'   {n}: 바뀌는 파일 {len(saved)}개를 덮어쓰기 전에 백업: {old}')
            for r in sorted(saved):
                say('     -', r)
        vers[n] = VERSION; mark('skill_versions', vers)
    report('키트 스킬 4개', not skipped, '→ ~/.claude/skills' + (f' (건너뜀: {", ".join(skipped)})' if skipped else ''))


# ── 8. 도구함 외부 스킬 (원래 저장소에서 고정 버전으로 받는다 — 키트에 넣어 다시 나눠 주지 않음)
def library():
    have = os.path.exists(LIB) and ST['installed'].get('library_version') == VERSION
    if have:
        return report('도구함 외부 스킬', True, LIB)
    if CHECK:
        return report('도구함 외부 스킬', False, '설치 예정(Remotion·Three.js·Motion·FFmpeg 스킬, 약 10MB)')
    tmp = LIB + '.new'
    shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
    for repo, sha, picks in LIBRARY:
        t = tarfile.open(fileobj=io.BytesIO(fetch(f'https://codeload.github.com/{repo}/tar.gz/{sha}')))
        root = t.getnames()[0].split('/')[0]
        for m in t.getmembers():
            rel = m.name[len(root) + 1:]
            if not m.isfile():
                continue
            for frm, to in picks:
                if rel == frm:  # 파일 하나
                    d = os.path.join(tmp, to)
                elif rel.startswith(frm + '/'):  # 폴더 통째로
                    d = os.path.join(tmp, to, rel[len(frm) + 1:])
                else:
                    continue
                os.makedirs(os.path.dirname(d), exist_ok=True)
                open(d, 'wb').write(t.extractfile(m).read())
    shutil.rmtree(LIB, ignore_errors=True); os.rename(tmp, LIB)
    mark('library', LIB); mark('library_version', VERSION)
    n = sum(1 for r, _, fs in os.walk(LIB) for f in fs if f == 'SKILL.md')
    report('도구함 외부 스킬', True, f'{n}개 → ~/.claude/skill-library')


# ── 9. 리모션 프로젝트 (~/remotion-cards). 이미 있으면 내 작업물을 덮어쓰지 않는다
def remotion():
    nm = os.path.join(RC, 'node_modules', 'remotion')
    if os.path.exists(nm):
        missing = [f for f in ('BrandStarter.jsx', 'brand_timing.json') if not os.path.exists(os.path.join(RC, 'src', f))]
        if missing and not CHECK:
            for f in ('src/BrandStarter.jsx', 'src/brand_timing.json', 'src/brand.example.json', 'audio/brand_sfx.py'):
                d = os.path.join(RC, f); os.makedirs(os.path.dirname(d), exist_ok=True)
                if not os.path.exists(d):
                    shutil.copy2(os.path.join(KIT, 'kit', 'remotion-template', f), d)
            say('   기존 리모션 프로젝트에 브랜드 세트 파일만 추가(등록은 src/index.jsx에 직접 — 브랜드 세트 스킬이 해 줌)')
        return report('Remotion 프로젝트', True, RC)
    if CHECK:
        return report('Remotion 프로젝트', False, '설치 예정(~/remotion-cards, 약 300MB)')
    if not os.path.exists(RC):
        shutil.copytree(os.path.join(KIT, 'kit', 'remotion-template'), RC)
        for a, b in (('cards.example.json', 'cards.json'), ('brand.example.json', 'brand.json')):
            if not os.path.exists(os.path.join(RC, 'src', b)):
                shutil.copy(os.path.join(RC, 'src', a), os.path.join(RC, 'src', b))
        os.makedirs(os.path.join(RC, 'public', 'brand'), exist_ok=True)
        mark('remotion_created', RC)
    npm = os.path.join(node_dir(), 'npm.cmd' if WIN else 'npm')
    npm = npm if os.path.exists(npm) else ('npm.cmd' if WIN else 'npm')
    run([npm, 'install', '--no-audit', '--no-fund'], cwd=RC, env=env_with_tools(), shell=WIN)
    npx = npm.replace('npm', 'npx')
    subprocess.run([npx, 'remotion', 'browser', 'ensure'], cwd=RC, env=env_with_tools(), shell=WIN)  # 렌더용 브라우저 미리 받기
    report('Remotion 프로젝트', True, RC)


# ── 10. 백업용 git (스킬·리모션 각각 내 컴퓨터 안 저장소)
def exclude_rebuildable(repo):
    """다시 만들 수 있는 큰 파일(node_modules 등)은 백업에서 뺀다. 내 .gitignore는 건드리지 않고 .git/info/exclude에 적는다."""
    rules = open(os.path.join(KIT, 'kit', 'remotion-template', '.gitignore'), encoding='utf-8').read()
    p = os.path.join(repo, '.git', 'info', 'exclude')
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'a', encoding='utf-8') as f:
        f.write('\n' + rules)


def git_repos():
    if not shutil.which('git'):
        return report('백업(git)', False, 'git 없음 — 기본 도구 준비 스크립트를 먼저 실행')
    repos = ([os.path.join(CLAUDE, 'skills', 'cut-edit')] if cutedit_is_ours() else []) + [RC]  # 내 스킬에는 손대지 않는다
    todo = [p for p in repos if os.path.exists(p) and not os.path.exists(os.path.join(p, '.git'))]
    if not todo:
        return report('백업(git)', True)
    if CHECK:
        return report('백업(git)', False, '준비 예정')
    ident = ['-c', 'user.name=cut-edit 로컬 백업', '-c', 'user.email=backup@localhost', '-c', 'core.autocrlf=false']
    for p in todo:
        subprocess.run(['git', 'init', '-q'], cwd=p, check=True)
        if p == RC:
            exclude_rebuildable(p)
        subprocess.run(['git', *ident, 'add', '-A'], cwd=p, check=True)
        subprocess.run(['git', *ident, 'commit', '-q', '-m', f'강의 키트 {VERSION} 설치'], cwd=p, check=True)
    report('백업(git)', True)


# ── 11. 클로드 설정: 한글 응답 + 출고 검사 훅
def claude_settings():
    md = os.path.join(CLAUDE, 'CLAUDE.md')
    text = open(md, encoding='utf-8').read() if os.path.exists(md) else ''
    sp = os.path.join(CLAUDE, 'settings.json')
    try:
        st = json.load(open(sp, encoding='utf-8')) if os.path.exists(sp) else {}
    except Exception:
        return report('클로드 설정', False, 'settings.json을 읽을 수 없어 건드리지 않음(직접 확인 필요)')
    fw = lambda p: p.replace(os.sep, '/')  # 훅은 bash로 실행되므로 슬래시 경로
    script = os.path.join(CLAUDE, 'skills', 'cut-edit', 'scripts', 'hook_release_gate.py')
    # 스크립트가 없으면 아무 일도 하지 않는다(없는 파일을 실행하면 종료 코드 2가 되어 클로드가 멈추지 못함)
    hook_cmd = f'if [ -f "{fw(script)}" ]; then PYTHONIOENCODING=utf-8 "{fw(sys.executable)}" -X utf8 "{fw(script)}"; fi'
    stops = st.get('hooks', {}).get('Stop', [])
    cmds = [h.get('command', '') for e in stops for h in e.get('hooks', [])]
    ours = cutedit_is_ours()
    add = ours and (CHECK or os.path.exists(script)) and not any('hook_release_gate.py' in c for c in cmds)
    broken = not os.path.exists(script) and not (CHECK and ours) and any(fw(script) in c for c in cmds)  # 전에 등록했는데 파일이 없는 훅
    note = '' if ours else '출고 검사 훅은 등록하지 않음(cut-edit가 키트 것이 아님)'
    if MARK_A in text and not add and not broken:
        return report('클로드 설정(한글 응답·출고 검사)', True, note)
    if CHECK:
        return report('클로드 설정(한글 응답·출고 검사)', False, ' / '.join(x for x in ('추가·정리 예정', note) if x))
    if MARK_A not in text:
        os.makedirs(CLAUDE, exist_ok=True)
        with open(md, 'a', encoding='utf-8') as f:
            f.write(f'\n{MARK_A}\n## 언어\n- 사용자에게 보이는 모든 글(답변, 진행 상황, 작업 목록, 명령 설명)은 한글로만 쓴다. 코드·명령어·파일명만 예외.\n'
                    '## 영상 편집 (강의 키트)\n- "컷편집 해줘" → cut-edit, "최종 검수해줘" → final-check, "참고 영상 봐줘" → reference-video, "브랜드 세트 만들어줘" → brand-set 스킬.\n'
                    f'- 설치 점검·업데이트·제거: `python ~/claude-capcut-kit/install/setup.py --check | --yes | --uninstall`\n{MARK_B}\n')
    if add or broken:
        if os.path.exists(sp) and not os.path.exists(sp + '.before-capcut-kit'):
            shutil.copy2(sp, sp + '.before-capcut-kit')
        stops = st.setdefault('hooks', {}).setdefault('Stop', [])
        if broken:
            for e in stops:
                e['hooks'] = [h for h in e.get('hooks', []) if fw(script) not in h.get('command', '')]
            stops[:] = [e for e in stops if e['hooks']]
            say('   파일이 없는 출고 검사 훅을 뺌')
        if add:
            stops.append({'hooks': [{'type': 'command', 'command': hook_cmd, 'timeout': 20, 'statusMessage': '캡컷 출고 검사 대기 확인'}]})
        json.dump(st, open(sp, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
    mark('claude_settings', True)
    report('클로드 설정(한글 응답·출고 검사)', True, note)


# ── 12. 캡컷 확인
def capcut():
    meta = (os.path.join(os.environ.get('LOCALAPPDATA', ''), 'CapCut', 'User Data', 'Projects', 'com.lveditor.draft', 'root_meta_info.json') if WIN
            else os.path.join(HOME, 'Movies', 'CapCut', 'User Data', 'Projects', 'com.lveditor.draft', 'root_meta_info.json'))
    if not os.path.exists(meta):
        return report('캡컷', False, '캡컷 데스크톱을 설치하고 한 번 실행해 새 프로젝트를 하나 만들어 주세요')
    r = json.load(open(meta, encoding='utf-8'))
    roots = {e.get('draft_root_path') for e in r.get('all_draft_store', []) if e.get('draft_root_path')} or {r.get('root_path')}
    report('캡컷', True, '프로젝트 저장 폴더: ' + ', '.join(sorted(x for x in roots if x)))


# ── 시험
def smoke():
    env = env_with_tools()
    out = os.path.join(tempfile.gettempdir(), 'capcut-kit-test.png')
    r = subprocess.run([sys.executable, os.path.join(CLAUDE, 'skills', 'cut-edit', 'scripts', 'render.py'), 'still', 'BrandIntro', out, '--frame', '100'],
                       env=env, capture_output=True, text=True)
    report('시험: 리모션 그림 렌더', r.returncode == 0 and os.path.exists(out), out if r.returncode == 0 else (r.stderr or r.stdout)[-300:])
    wc = os.path.join(BIN, 'whisper-cli.exe' if WIN else 'whisper-cli')
    if os.path.exists(wc):
        r = subprocess.run([wc, '--help'], capture_output=True, text=True, env=env)
        report('시험: 받아쓰기 실행', r.returncode == 0, '' if r.returncode == 0 else (r.stderr or '')[-200:])
    ae = shutil.which('auto-editor', path=env['PATH'])
    if NO_AE and not ae:
        return report('시험: 무음 분석(Auto-Editor) 실행', None, '인텔 맥은 설치하지 않아 건너뜀')
    r = subprocess.run([ae or 'auto-editor', '--version'], capture_output=True, text=True, env=env) if ae else None
    report('시험: 무음 분석(Auto-Editor) 실행', bool(r and r.returncode == 0), (r.stdout.strip() if r else '찾을 수 없음'))


# ── 제거
def uninstall():
    inst = ST.get('installed', {})
    say('이 키트가 설치한 것만 지웁니다. 내 작업물(~/remotion-cards, 영상 폴더, 캡컷 프로젝트)은 남깁니다.')
    for n in inst.get('skills', []):
        p = os.path.join(CLAUDE, 'skills', n)
        if os.path.exists(p):
            if n == 'cut-edit':  # 내 학습기록은 따로 남겨 둔다
                keep = os.path.join(STATE_DIR, 'cut-edit-학습기록_보관'); shutil.rmtree(keep, ignore_errors=True)
                for k in KEEP_ON_UPDATE:
                    if os.path.exists(os.path.join(p, k)):
                        shutil.copytree(os.path.join(p, k), os.path.join(keep, k))
                say('   내 학습기록은 남겨 둠:', keep)
            rmtree(p); say('   지움:', p)
    for key in ('library', 'video2x', 'whisper_dir', 'whisper_src', 'whisper_models', 'node'):
        p = inst.get(key)
        if p and os.path.exists(p):
            rmtree(p); say('   지움:', p)
    for f in ('whisper-cli', 'whisper-cli.exe'):
        p = os.path.join(BIN, f)
        if inst.get('whisper_exe') and os.path.exists(p):
            os.remove(p)
    pips = [p for p in inst.get('pip', []) if p != 'pillow']
    if pips:
        subprocess.run([sys.executable, '-m', 'pip', 'uninstall', '-y', *pips])
    md = os.path.join(CLAUDE, 'CLAUDE.md')
    if os.path.exists(md):
        s = open(md, encoding='utf-8').read()
        s2 = re.sub(r'\n?' + re.escape(MARK_A) + r'.*?' + re.escape(MARK_B) + r'\n?', '\n', s, flags=re.S)
        if s2 != s:
            open(md, 'w', encoding='utf-8').write(s2); say('   클로드 지침에서 키트 부분을 뺌')
    sp = os.path.join(CLAUDE, 'settings.json')
    if os.path.exists(sp):
        try:
            st = json.load(open(sp, encoding='utf-8'))
            stops = st.get('hooks', {}).get('Stop', [])
            new = [e for e in stops if not any('hook_release_gate.py' in h.get('command', '') for h in e.get('hooks', []))]
            if len(new) != len(stops):
                st['hooks']['Stop'] = new; json.dump(st, open(sp, 'w', encoding='utf-8'), ensure_ascii=False, indent=2); say('   출고 검사 훅을 뺌')
        except Exception:
            say('   settings.json을 읽지 못해 훅은 그대로 둠')
    if WIN and inst.get('path'):
        import winreg
        k = winreg.OpenKey(winreg.HKEY_CURRENT_USER, 'Environment', 0, winreg.KEY_READ | winreg.KEY_WRITE)
        cur, typ = winreg.QueryValueEx(k, 'Path')
        winreg.SetValueEx(k, 'Path', 0, typ, ';'.join(p for p in cur.split(';') if p and p not in inst['path']))
        say('   명령 경로에서 키트 항목을 뺌')
    elif inst.get('path'):
        prof = inst['path']; s = open(prof, encoding='utf-8').read()
        open(prof, 'w', encoding='utf-8').write(re.sub(r'\n# ' + re.escape(MARK_A) + r'.*?# ' + re.escape(MARK_B) + r'\n', '\n', s, flags=re.S))
    os.remove(STATE)
    say('\n제거 끝. ~/remotion-cards(내 그래픽·브랜드 세트)는 남겼습니다. 필요 없으면 직접 지우세요. ffmpeg·파이썬·git은 다른 프로그램도 쓰므로 그대로 둡니다.')


if __name__ == '__main__':
    say(f"== 영상 편집 강의 키트 {VERSION} — {'점검' if CHECK else '시험' if TEST else '제거' if UNINSTALL else '설치'} ({platform.system()} {platform.machine()}, 파이썬 {platform.python_version()}) ==")
    if sys.version_info < (3, 9):
        sys.exit('파이썬 3.9 이상이 필요합니다. 기본 도구 준비 스크립트(install/windows.ps1 또는 install/mac.sh)를 먼저 실행하세요.')
    if UNINSTALL:
        uninstall(); sys.exit(0)
    if TEST:
        smoke()
    else:
        if not CHECK and not YES:
            if input('빠진 것을 내 계정 폴더에 설치합니다(관리자 권한 필요 없음). 계속할까요? [y/N] ').strip().lower() not in ('y', 'yes', 'ㅛ'):
                sys.exit('취소했습니다.')
        steps = [ffmpeg, node, pip_tools, *(() if '--no-whisper' in A else (whisper,)), video2x, path_entries, kit_skills, library, remotion, git_repos, claude_settings, capcut]
        for step in steps:
            try:
                step()
            except Exception as e:
                report(step.__name__, False, f'오류: {e}')
        if not CHECK:
            save_state(ST)
    bad = [n for n, ok, _ in rows if ok is False]
    say('\n결과:', '모두 준비됨 ✅' if not bad else ('설치할 것 → ' if CHECK else '준비 안 된 것 → ') + ', '.join(bad))
    sys.exit(1 if bad and not CHECK else 0)
