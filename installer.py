#!/usr/bin/python3
# Wine for Marmoset Toolbag - fixes for Marmoset Toolbag in Bottles.
#
#   1. Rendered/opened images (.png .jpg .tga .exr .psd .tif .hdr) open in the Linux image viewer
#      instead of Wine's Internet Explorer (or nothing).
#   2. Menu entry with Toolbag's own icon.
#   3. Only one Toolbag at a time (a second launch would freeze Bottles).
#   4. Checks the bottle settings Toolbag needs (DXVK, VKD3D-Proton for DirectX 12, NVAPI).
#   5. The launcher creates /dev/nvidia-uvm before a start if it's missing (NVIDIA only).
#   6. Native GNOME/KDE file dialogs (Open, Import, Save...) instead of Wine's Windows 95 ones.
#   7. GNOME message boxes, full size after minimize, no black box left on screen.
#   8. Fast menus and popups without black flashes (patched Wine runner, soda-11.0-10 only).
#   9. GPU denoising (NVIDIA OptiX) works: CUDA and OptiX bridges in that runner (NVIDIA only).
#  10. A running Toolbag shows Toolbag's icon in the dock, not Bottles'.
#
# Run it again after a Bottles update: Bottles sometimes resets the bottle's file associations.
# Undo: sh install.sh --uninstall

import argparse, hashlib, json, os, re, shutil, struct, subprocess, sys, time, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
STATE = '.wine-for-marmoset-toolbag.json'
TAG = 'wine-for-marmoset-toolbag'
APP_NAME = 'Marmoset Toolbag'
EXE = 'toolbag.exe'
DATA = os.path.expanduser(os.environ.get('XDG_DATA_HOME', '~/.local/share'))
ASSUME_YES = False
QUIET = False

# 6-7: files next to toolbag.exe (comdlg32 proxy + its helpers) and in system32 (file dialog shim)
EXE_DIR_FILES = ('comdlg32.dll', 'tbmsgbox.py', 'tbwmfix.py')
SYSTEM32_FILES = ('zbfiledlg.dll', 'zbfiledlg.py')
CLSIDS = ('DC1C5A9C-E88A-4DDE-A5A1-60F82A20AEF7',   # FileOpenDialog
          'C0B4E2F3-BA21-4773-8DBA-335EC946EB8B')   # FileSaveDialog
KNOWN_DLLS = 'System\\\\ControlSet001\\\\Control\\\\Session Manager\\\\KnownDLLs'
OVERRIDE_KEY = 'Software\\\\Wine\\\\AppDefaults\\\\toolbag.exe\\\\DllOverrides'

# 8: patched winex11.so in a copy of the soda-11.0-10 runner
BASE_RUNNER = 'soda-11.0-10'
FIX_RUNNER = 'soda-11.0-10-toolbag'
WINEX11 = 'lib/wine/x86_64-unix/winex11.so'
WINEX11_BASE_SHA256 = '8e52ca306af5b2a7de6567dd5258b8c9a1890565d5a4f30f80e9ecdf1351c4ff'
RUNNER_MARKER = '.' + 'wine-for-marmoset-toolbag'

# 9: CUDA + OptiX bridges (files/ name -> place in the runner copy); fake DLLs also in system32
GPU_RUNNER_FILES = (('nvcuda.dll', 'lib/wine/x86_64-windows/nvcuda.dll'),
                    ('nvoptix.dll', 'lib/wine/x86_64-windows/nvoptix.dll'),
                    ('nvcuda.dll.so', 'lib/wine/x86_64-unix/nvcuda.dll.so'),
                    ('nvoptix.dll.so', 'lib/wine/x86_64-unix/nvoptix.dll.so'))
GPU_SYSTEM32_FILES = ('nvcuda.dll', 'nvoptix.dll')

OPEN_CMD = '"C:\\windows\\system32\\winebrowser.exe" "%1"'
# Wine's own image classes: their "open" points to Internet Explorer
IMAGE_CLASSES = ('pngfile', 'jpegfile', 'pjpegfile', 'giffile')
# extensions Wine knows nothing about: they get the class "hostimage"
HOST_EXTS = ('.tga', '.exr', '.psd', '.tif', '.tiff', '.hdr')


def say(msg=''):
    if not QUIET:
        print(msg, flush=True)


def ok(msg):
    say('  [ok] ' + msg)


def warn(msg):
    say('  [!]  ' + msg)


def die(msg):
    say('\nERROR: ' + msg)
    sys.exit(1)


def ask(question, default=False):
    if ASSUME_YES:
        return True
    hint = '[Y/n]' if default else '[y/N]'
    ans = input(f'{question} {hint} ').strip().lower()
    return default if not ans else ans in ('y', 'yes', 'i', 'igen')


# ---- Bottles ----------------------------------------------------------------

def find_bottles_root():
    for p in ('~/.var/app/com.usebottles.bottles/data/bottles', '~/.local/share/bottles'):
        p = os.path.expanduser(p)
        if os.path.isdir(os.path.join(p, 'bottles')):
            return p
    die('Bottles was not found (neither Flatpak nor native).')


def find_exe(bdir):
    """Unix path of toolbag.exe in the bottle, or None."""
    for pf in ('Program Files', 'Program Files (x86)'):
        base = os.path.join(bdir, 'drive_c', pf)
        if not os.path.isdir(base):
            continue
        for dirpath, dirs, files in os.walk(base):
            if dirpath[len(base):].count(os.sep) >= 3:
                dirs[:] = []
            for f in files:
                if f.lower() == EXE:
                    return os.path.join(dirpath, f)
    return None


def find_app_bottles(root):
    bdir = os.path.join(root, 'bottles')
    return [n for n in sorted(os.listdir(bdir)) if find_exe(os.path.join(bdir, n))]


def find_program(yml):
    """Name of the Toolbag program entry in bottle.yml."""
    text = open(yml, encoding='utf-8').read()
    for block in re.split(r'\n    [0-9a-f-]{36}:\n', text):
        if re.search(r'executable: .*\b%s\s*$' % re.escape(EXE), block, re.I | re.M):
            m = re.search(r'^        name: (.+)$', block, re.M)
            if m:
                return m.group(1).strip().strip("'\"")
    return None


def bottle_param(yml, key):
    m = re.search(r'^Parameters:\n((?:  .*\n)+)', open(yml, encoding='utf-8').read(), re.M)
    if m:
        v = re.search(r'^    %s: (.*)$' % re.escape(key), m.group(1), re.M)
        if v:
            return v.group(1).strip().strip("'\"")
    return None


def bottle_running(bdir):
    """True if any Wine process of this bottle is alive (it would overwrite the registry on exit)."""
    for pid in os.listdir('/proc'):
        if not pid.isdigit():
            continue
        try:
            env = open(f'/proc/{pid}/environ', 'rb').read().split(b'\0')
        except OSError:
            continue
        if ('WINEPREFIX=' + bdir).encode() in env:
            comm = open(f'/proc/{pid}/comm').read().strip()
            if comm == 'wineserver' or comm.lower().endswith('.exe'):
                return True
    return False


# ---- registry (Wine .reg text) -------------------------------------------------

def reg_str(s):
    return '"' + s.replace('\\', '\\\\').replace('"', '\\"') + '"'


def _section(text, key):
    m = re.search(r'^\[' + re.escape(key) + r'\][^\n]*\n', text, re.M | re.I)
    if not m:
        return None
    end = text.find('\n\n', m.end())
    return m.end(), (len(text) if end < 0 else end + 1)


def reg_get(text, key, name=None):
    """Raw value (as written in the file) or None."""
    s = _section(text, key)
    if not s:
        return None
    lhs = '@' if name is None else '"%s"' % name
    m = re.search('^' + re.escape(lhs) + '=(.*)$', text[s[0]:s[1]], re.M | re.I)
    return m.group(1) if m else None


def reg_set(text, key, value, name=None):
    """value: raw (e.g. reg_str(...)); None deletes the value."""
    lhs = '@' if name is None else '"%s"' % name
    s = _section(text, key)
    if not s:
        if value is None:
            return text
        return text.rstrip('\n') + f'\n\n[{key}] {int(time.time())}\n{lhs}={value}\n'
    a, b = s
    body = text[a:b]
    pat = re.compile('^' + re.escape(lhs) + '=.*\n', re.M | re.I)
    if value is None:
        body = pat.sub('', body, 1)
    elif pat.search(body):
        body = pat.sub(lambda _: f'{lhs}={value}\n', body, 1)
    else:
        body += f'{lhs}={value}\n'
    return text[:a] + body + text[b:]


def cls_key(c):
    return 'Software\\\\Classes\\\\' + c


def open_key(c):
    return cls_key(c) + '\\\\shell\\\\open\\\\command'


def image_changes():
    """(key, name, new raw value) for fix 1."""
    out = [(open_key(c), None, reg_str(OPEN_CMD)) for c in IMAGE_CLASSES]
    out.append((open_key('hostimage'), None, reg_str(OPEN_CMD)))
    out += [(cls_key(e), None, reg_str('hostimage')) for e in HOST_EXTS]
    return out


# ---- icon from the .exe ----------------------------------------------------------

def exe_icon_png(path):
    """Largest icon of a Windows .exe as PNG bytes (or None)."""
    d = open(path, 'rb').read()
    pe = struct.unpack_from('<I', d, 0x3c)[0]
    nsec = struct.unpack_from('<H', d, pe + 6)[0]
    opt = pe + 24
    magic = struct.unpack_from('<H', d, opt)[0]
    rsrc_rva = struct.unpack_from('<I', d, opt + (112 if magic == 0x20b else 96) + 2 * 8)[0]
    sec = opt + struct.unpack_from('<H', d, pe + 20)[0]
    for i in range(nsec):
        va, size, raw = struct.unpack_from('<III', d, sec + i * 40 + 12)
        if va <= rsrc_rva < va + max(size, 1):
            base, delta = raw + rsrc_rva - va, va - raw
            break
    else:
        return None

    def entries(off):
        named, ids = struct.unpack_from('<HH', d, base + off + 12)
        for j in range(named + ids):
            name, child = struct.unpack_from('<II', d, base + off + 16 + j * 8)
            yield name, child

    def leaf(child):
        while child & 0x80000000:          # descend to the first language
            child = next(entries(child & 0x7fffffff))[1]
        rva, size = struct.unpack_from('<II', d, base + child)
        return d[rva - delta:rva - delta + size]

    types = dict(entries(0))
    if 14 not in types or 3 not in types:
        return None
    icons = {n: c for n, c in entries(types[3] & 0x7fffffff)}
    group = leaf(next(entries(types[14] & 0x7fffffff))[1])
    best = None
    for j in range(struct.unpack_from('<H', group, 4)[0]):
        w, h, _, _, _, bpp, size, nid = struct.unpack_from('<BBBBHHIH', group, 6 + j * 14)
        key = ((w or 256), bpp)
        if nid in icons and (best is None or key > best[0]):
            best = (key, nid)
    if not best:
        return None
    img = leaf(icons[best[1]])
    if img[:4] == b'\x89PNG':
        return img
    w = best[0][0]
    if struct.unpack_from('<H', img, 14)[0] != 32:
        return None
    px = img[struct.unpack_from('<I', img, 0)[0]:]
    rows = []
    for y in range(w):
        src = px[(w - 1 - y) * w * 4:(w - y) * w * 4]
        row = bytearray(src)
        row[0::4], row[2::4] = src[2::4], src[0::4]
        rows.append(b'\0' + bytes(row))
    chunk = lambda t, b: struct.pack('>I', len(b)) + t + b + struct.pack('>I', zlib.crc32(t + b) & 0xffffffff)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, w, 8, 6, 0, 0, 0)) +
            chunk(b'IDAT', zlib.compress(b''.join(rows), 9)) + chunk(b'IEND', b''))


def png_size(png):
    return struct.unpack_from('>I', png, 16)[0]


# ---- menu entry + launcher ---------------------------------------------------------

def menu_entries(bottle, program):
    """Existing .desktop files (yours or Bottles') that start this program from this bottle."""
    apps = os.path.join(DATA, 'applications')
    found = []
    if not os.path.isdir(apps):
        return found
    for f in sorted(os.listdir(apps)):
        p = os.path.join(apps, f)
        if not f.endswith('.desktop') or f == TAG + '.desktop' or not os.path.isfile(p):
            continue
        m = re.search(r'^Exec=(.*)$', open(p, encoding='utf-8', errors='replace').read(), re.M)
        if not m:
            continue
        ex = m.group(1)
        if (re.search(r'(-b|--bottle)\s+["\']?%s["\']?(\s|$)' % re.escape(bottle), ex) and
                re.search(r'(-p|--program)\s+["\']?%s["\']?(\s|$)' % re.escape(program), ex)) or \
                ex.strip() == os.path.expanduser('~/.local/bin/' + TAG):
            found.append(p)
    return found


def install_launcher(root, bottle, bdir, program, exe, state):
    flatpak = '/.var/app/com.usebottles.bottles/' in root
    cli = 'flatpak run --command=bottles-cli com.usebottles.bottles' if flatpak else 'bottles-cli'

    png = exe_icon_png(exe)
    icon = TAG
    if png:
        size = png_size(png)
        d = os.path.join(DATA, 'icons', 'hicolor', f'{size}x{size}', 'apps')
        os.makedirs(d, exist_ok=True)
        open(os.path.join(d, TAG + '.png'), 'wb').write(png)
        subprocess.run(['gtk-update-icon-cache', '-f', '-t', os.path.join(DATA, 'icons', 'hicolor')],
                       capture_output=True)
    else:
        icon = 'applications-graphics'

    launcher = os.path.expanduser('~/.local/bin/' + TAG)
    os.makedirs(os.path.dirname(launcher), exist_ok=True)
    script = open(os.path.join(HERE, 'files', 'launch.sh')).read()
    for key, value in (('CLI', cli), ('BOTTLE', bottle), ('PROGRAM', program), ('PREFIX', bdir),
                       ('EXE', os.path.basename(exe)), ('NAME', APP_NAME), ('ICON', icon),
                       ('REPAIR', keep_copy())):
        script = script.replace('@%s@' % key, value.replace("'", "'\\''"))
    with open(launcher, 'w') as f:
        f.write(script)
    os.chmod(launcher, 0o755)

    apps = os.path.join(DATA, 'applications')
    os.makedirs(apps, exist_ok=True)
    own = os.path.join(apps, TAG + '.desktop')
    existing = menu_entries(bottle, program)
    if existing:
        # keep the user's entry (and its place in the dock), only route it through the launcher
        for p in existing:
            text = open(p, encoding='utf-8').read()
            if not os.path.exists(p + '.bak-' + TAG):
                shutil.copy2(p, p + '.bak-' + TAG)
            state.setdefault('menu', [])
            if p not in state['menu']:
                state['menu'].append(p)
            text = re.sub(r'^Exec=.*$', 'Exec=' + launcher, text, count=1, flags=re.M)
            open(p, 'w', encoding='utf-8').write(text)
            ok('menu entry %s now starts Toolbag through the launcher' % os.path.basename(p))
        if os.path.exists(own):
            os.unlink(own)
        entries = existing
    else:
        with open(own, 'w') as f:
            f.write('[Desktop Entry]\nType=Application\nName=Marmoset Toolbag\n'
                    f'Comment=Marmoset Toolbag ({bottle} bottle)\nExec={launcher}\n'
                    f'Icon={icon}\nCategories=Graphics;3DGraphics;\nStartupNotify=true\n'
                    'StartupWMClass=steam_proton\n')
        ok('menu entry "Marmoset Toolbag" created (with Toolbag\'s own icon)')
        entries = [own]
    subprocess.run(['update-desktop-database', apps], capture_output=True)
    ok('a second Toolbag can\'t be started by accident (you get a notification instead)')
    return entries


def uninstall_launcher(state):
    for p in state.get('menu', []):
        if os.path.exists(p + '.bak-' + TAG):
            shutil.move(p + '.bak-' + TAG, p)
            ok('menu entry %s restored' % os.path.basename(p))
    for p in (os.path.join(DATA, 'applications', TAG + '.desktop'), os.path.expanduser('~/.local/bin/' + TAG)):
        if os.path.exists(p):
            os.unlink(p)
    for d in os.listdir(os.path.join(DATA, 'icons', 'hicolor')) if os.path.isdir(os.path.join(DATA, 'icons', 'hicolor')) else ():
        p = os.path.join(DATA, 'icons', 'hicolor', d, 'apps', TAG + '.png')
        if os.path.exists(p):
            os.unlink(p)
    subprocess.run(['update-desktop-database', os.path.join(DATA, 'applications')], capture_output=True)
    ok('launcher and icon removed')


# ---- 6-7: native dialogs and window fixes ---------------------------------------------

def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def files_dir():
    """files/ of this package (or of the copy the installer keeps for --repair)."""
    return os.path.join(HERE, 'files')


def copy_if_changed(src, dst):
    if os.path.exists(dst) and sha256(dst) == sha256(src):
        return False
    tmp = dst + '.new'
    shutil.copy2(src, tmp)
    os.replace(tmp, dst)          # never overwrite a DLL in place: a running Wine may have it mapped
    return True


def native_changes(system_reg_text, user_reg_text):
    """The registry values fixes 6-7 need: [(file, key, name, raw value or None)]"""
    out = [('system', 'Software\\\\Classes\\\\CLSID\\\\{%s}\\\\InprocServer32' % c, None,
            reg_str('C:\\windows\\system32\\zbfiledlg.dll')) for c in CLSIDS]
    # comdlg32 is a "known DLL", always loaded from system32; Toolbag's own copy needs it off that list
    out.append(('system', KNOWN_DLLS, 'comdlg32', None))
    out.append(('user', OVERRIDE_KEY, 'comdlg32', reg_str('native,builtin')))
    return out


def apply_native(bdir, exe, state, quiet=False):
    """Fixes 6-7. Returns the number of things changed."""
    changed = 0
    exe_dir = os.path.dirname(exe)
    sys32 = os.path.join(bdir, 'drive_c', 'windows', 'system32')
    for f in EXE_DIR_FILES:
        changed += copy_if_changed(os.path.join(files_dir(), f), os.path.join(exe_dir, f))
    for f in SYSTEM32_FILES:
        changed += copy_if_changed(os.path.join(files_dir(), f), os.path.join(sys32, f))
    st = state.setdefault('native', {'old': {}})
    st['exe_dir'] = exe_dir
    texts = {}
    for which in ('system', 'user'):
        path = os.path.join(bdir, which + '.reg')
        texts[which] = open(path, encoding='utf-8', errors='surrogateescape').read()
        if not os.path.exists(path + '.bak-' + TAG):
            shutil.copy2(path, path + '.bak-' + TAG)
    dirty = set()
    for which, key, name, value in native_changes(texts['system'], texts['user']):
        cur = reg_get(texts[which], key, name)
        if cur != value:
            st['old'].setdefault('%s|%s|%s' % (which, key, name or '@'), cur)
            texts[which] = reg_set(texts[which], key, value, name)
            dirty.add(which)
            changed += 1
    for which in dirty:
        open(os.path.join(bdir, which + '.reg'), 'w', encoding='utf-8', errors='surrogateescape').write(texts[which])
    return changed


def remove_native(bdir, state):
    st = state.get('native')
    if not st:
        return
    for f in EXE_DIR_FILES:
        p = os.path.join(st.get('exe_dir', ''), f)
        if os.path.exists(p):
            os.unlink(p)
    for f in SYSTEM32_FILES:
        p = os.path.join(bdir, 'drive_c', 'windows', 'system32', f)
        if os.path.exists(p):
            os.unlink(p)
    texts = {w: open(os.path.join(bdir, w + '.reg'), encoding='utf-8', errors='surrogateescape').read()
             for w in ('system', 'user')}
    for k, old in st.get('old', {}).items():
        which, key, name = k.split('|', 2)
        texts[which] = reg_set(texts[which], key, old, None if name == '@' else name)
    for w, t in texts.items():
        open(os.path.join(bdir, w + '.reg'), 'w', encoding='utf-8', errors='surrogateescape').write(t)
    ok('native file dialogs, message boxes and window fixes removed')


# ---- 8: patched Wine runner -------------------------------------------------------------

def read_yaml_value(path, key):
    with open(path, encoding='utf-8') as f:
        for line in f:
            if line.startswith(key + ':'):
                return line.split(':', 1)[1].strip().strip("'\"")
    return None


def set_yaml_value(path, key, value):
    text = open(path, encoding='utf-8').read()
    text, n = re.subn(r'^%s:.*$' % re.escape(key), '%s: %s' % (key, value), text, count=1, flags=re.M)
    if n:
        open(path, 'w', encoding='utf-8').write(text)
    return n


def runner_ok(root):
    dst = os.path.join(root, 'runners', FIX_RUNNER)
    if not (os.path.exists(os.path.join(dst, RUNNER_MARKER)) and
            sha256(os.path.join(dst, WINEX11)) == sha256(os.path.join(files_dir(), 'winex11.so'))):
        return False
    for name, rel in GPU_RUNNER_FILES:
        p = os.path.join(dst, rel)
        if not os.path.exists(p) or sha256(p) != sha256(os.path.join(files_dir(), name)):
            return False
    return True


def build_runner(root):
    """Copy of soda-11.0-10 (hard links, no extra space) with the patched winex11.so.
    Returns an error message or None."""
    src = os.path.join(root, 'runners', BASE_RUNNER)
    dst = os.path.join(root, 'runners', FIX_RUNNER)
    if not os.path.isdir(src):
        return f'runner {BASE_RUNNER} is not installed (Bottles: Preferences -> Runners)'
    if sha256(os.path.join(src, WINEX11)) != WINEX11_BASE_SHA256:
        return f'{BASE_RUNNER} is not the build the patch was made for'
    if os.path.isdir(dst):
        if not os.path.exists(os.path.join(dst, RUNNER_MARKER)):
            return f'a runner called {FIX_RUNNER} already exists and was not made by this script'
        shutil.rmtree(dst)
    shutil.copytree(src, dst, symlinks=True, copy_function=os.link)
    p = os.path.join(dst, WINEX11)
    os.unlink(p)                                  # break the hard link before writing
    shutil.copy2(os.path.join(files_dir(), 'winex11.so'), p)
    for name, rel in GPU_RUNNER_FILES:            # 9: CUDA + OptiX bridges
        p = os.path.join(dst, rel)
        if os.path.lexists(p):
            os.unlink(p)                          # soda's nvcuda.dll is a hard link to an empty stub
        shutil.copy2(os.path.join(files_dir(), name), p)
    open(os.path.join(dst, RUNNER_MARKER), 'w').write('made by wine-for-marmoset-toolbag; safe to delete with '
                                                       'sh install.sh --uninstall\n')
    return None


def apply_runner(root, bdir, state):
    yml = os.path.join(bdir, 'bottle.yml')
    cur = read_yaml_value(yml, 'Runner')
    if cur not in (BASE_RUNNER, FIX_RUNNER):
        warn(f'the bottle uses the runner {cur}; the menu fix needs {BASE_RUNNER}, skipped.')
        return
    if not runner_ok(root):
        err = build_runner(root)
        if err:
            warn(err + ', skipped.')
            return
    if cur != FIX_RUNNER:
        state['runner'] = cur
        set_yaml_value(yml, 'Runner', FIX_RUNNER)
    ok(f'the bottle uses {FIX_RUNNER}: {BASE_RUNNER} with a patched winex11.so (source in src/winex11)')


def remove_runner(root, bdir, state):
    yml = os.path.join(bdir, 'bottle.yml')
    if read_yaml_value(yml, 'Runner') == FIX_RUNNER:
        set_yaml_value(yml, 'Runner', state.get('runner') or BASE_RUNNER)
        ok('bottle runner set back to ' + (state.get('runner') or BASE_RUNNER))
    dst = os.path.join(root, 'runners', FIX_RUNNER)
    users = [b for b in os.listdir(os.path.join(root, 'bottles'))
             if read_yaml_value(os.path.join(root, 'bottles', b, 'bottle.yml') , 'Runner') == FIX_RUNNER] \
        if os.path.isdir(os.path.join(root, 'bottles')) else []
    if os.path.exists(os.path.join(dst, RUNNER_MARKER)) and not users:
        shutil.rmtree(dst)
        ok(f'runner {FIX_RUNNER} removed')


# ---- 9: GPU denoising (CUDA + OptiX bridges) ----------------------------------------------

def has_nvidia():
    return os.path.exists('/proc/driver/nvidia/version')


def apply_gpu(root, bdir, state):
    """Fix 9. Needs NVIDIA and the bottle on the runner copy (which carries the bridges).
    Returns True if it is in place."""
    if not has_nvidia():
        return False
    if read_yaml_value(os.path.join(bdir, 'bottle.yml'), 'Runner') != FIX_RUNNER or not runner_ok(root):
        return False
    sys32 = os.path.join(bdir, 'drive_c', 'windows', 'system32')
    for f in GPU_SYSTEM32_FILES:
        copy_if_changed(os.path.join(files_dir(), f), os.path.join(sys32, f))
    st = state.setdefault('gpu', {'old': {}})
    path = os.path.join(bdir, 'user.reg')
    text = open(path, encoding='utf-8', errors='surrogateescape').read()
    # soda's wine.inf disables nvcuda for every program; turn it on for toolbag.exe only
    cur = reg_get(text, OVERRIDE_KEY, 'nvcuda')
    if cur != reg_str('builtin'):
        if not os.path.exists(path + '.bak-' + TAG):
            shutil.copy2(path, path + '.bak-' + TAG)
        st['old'].setdefault('nvcuda', cur)
        text = reg_set(text, OVERRIDE_KEY, reg_str('builtin'), 'nvcuda')
        open(path, 'w', encoding='utf-8', errors='surrogateescape').write(text)
    return True


def remove_gpu(root, bdir, state):
    st = state.get('gpu')
    if not st:
        return
    sys32 = os.path.join(bdir, 'drive_c', 'windows', 'system32')
    stub = os.path.join(root, 'runners', BASE_RUNNER, 'lib', 'wine', 'x86_64-windows', 'nvcuda.dll')
    if os.path.exists(stub):
        copy_if_changed(stub, os.path.join(sys32, 'nvcuda.dll'))     # Wine's own placeholder again
    elif os.path.exists(os.path.join(sys32, 'nvcuda.dll')):
        os.unlink(os.path.join(sys32, 'nvcuda.dll'))
    if os.path.exists(os.path.join(sys32, 'nvoptix.dll')):
        os.unlink(os.path.join(sys32, 'nvoptix.dll'))
    path = os.path.join(bdir, 'user.reg')
    text = open(path, encoding='utf-8', errors='surrogateescape').read()
    text = reg_set(text, OVERRIDE_KEY, st.get('old', {}).get('nvcuda'), 'nvcuda')
    open(path, 'w', encoding='utf-8', errors='surrogateescape').write(text)
    state.pop('gpu', None)
    ok('GPU denoising bridges removed')


# ---- the copy the launcher uses to put things back ---------------------------------------

def keep_copy():
    """Copies installer.py and files/ to ~/.local/share/wine-for-marmoset-toolbag (for --repair)."""
    dst = os.path.join(DATA, TAG)
    if os.path.abspath(HERE) == os.path.abspath(dst):
        return os.path.join(dst, 'installer.py')
    os.makedirs(os.path.join(dst, 'files'), exist_ok=True)
    shutil.copy2(os.path.abspath(__file__), os.path.join(dst, 'installer.py'))
    for f in os.listdir(files_dir()):
        shutil.copy2(os.path.join(files_dir(), f), os.path.join(dst, 'files', f))
    return os.path.join(dst, 'installer.py')


def repair(root, bottle):
    """Called by the launcher before a start: puts back what Bottles may have reset. Quiet, never asks."""
    bdir = os.path.join(root, 'bottles', bottle)
    state_path = os.path.join(bdir, STATE)
    if not os.path.exists(state_path) or bottle_running(bdir):
        return
    state = json.load(open(state_path))
    exe = find_exe(bdir)
    if state.get('native') and exe:
        apply_native(bdir, exe, state)
    yml = os.path.join(bdir, 'bottle.yml')
    if read_yaml_value(yml, 'Runner') == FIX_RUNNER and not runner_ok(root):
        if build_runner(root):                  # can't rebuild: go back to the plain runner
            set_yaml_value(yml, 'Runner', state.get('runner') or BASE_RUNNER)
    if state.get('gpu'):
        apply_gpu(root, bdir, state)
    json.dump(state, open(state_path, 'w'), indent=1)


# ---- own icon in the dock ------------------------------------------------------------
# GNOME shows a window under a menu entry's icon only if the entry's StartupWMClass is the window's
# class and, for a window from the Bottles Flatpak sandbox, only if the entry's file name starts with
# "com.usebottles.bottles." - otherwise the window counts as Bottles itself, with Bottles' icon.
# The class: Proton-based runners (soda, GE, ...) call every window "steam_proton", or
# "steam_app_<SteamAppId>" when that variable is set; plain Wine uses the exe name in lower case.

FLATPAK_ID = 'com.usebottles.bottles'
DOCK_WINEX11 = ('lib/wine/x86_64-unix/winex11.so', 'lib64/wine/x86_64-unix/winex11.so',
           'files/lib/wine/x86_64-unix/winex11.so', 'files/lib64/wine/x86_64-unix/winex11.so')


def proton_style(root, yml):
    runner = os.path.join(root, 'runners', read_yaml_value(yml, 'Runner') or '-')
    for f in DOCK_WINEX11:
        try:
            with open(os.path.join(runner, f), 'rb') as fh:
                return b'steam_app_%s' in fh.read()
        except OSError:
            pass
    return False


def _env_block(text):
    return re.search(r'^Environment_Variables:[ \t]*\n((?:[ \t]+\S.*\n)*)', text, re.M)


def get_env_var(yml, key):
    m = _env_block(open(yml, encoding='utf-8').read())
    k = m and re.search(r'^[ \t]+%s:[ \t]*(.*)$' % re.escape(key), m.group(1), re.M)
    return k.group(1).strip().strip('\'"') if k else None


def set_env_var(yml, key, value):
    """Sets (or with None removes) one of the bottle's environment variables in bottle.yml."""
    text = open(yml, encoding='utf-8').read()
    text = re.sub(r'^Environment_Variables:[ \t]*\{\}[ \t]*$', 'Environment_Variables:', text, count=1,
                  flags=re.M)
    m = _env_block(text)
    if not m:
        return False
    block = re.sub(r'^[ \t]+%s:.*\n' % re.escape(key), '', m.group(1), flags=re.M)
    if value is not None:
        block += f'    {key}: {value}\n'
    text = text[:m.start()] + 'Environment_Variables:' + ('\n' if block else ' {}\n') + block + text[m.end():]
    open(yml, 'w', encoding='utf-8').write(text)
    return True


def window_class(root, yml, exe, app_id, state):
    """Class of the program's windows; on a Proton-based runner it gets its own (SteamAppId)."""
    if not proton_style(root, yml):
        return os.path.basename(exe).lower()
    cur = get_env_var(yml, 'SteamAppId')
    if cur:
        return 'steam_app_' + cur
    if set_env_var(yml, 'SteamAppId', app_id):
        state['steam_app_id'] = app_id
        return 'steam_app_' + app_id
    return 'steam_proton'


def rename_favorite(old, new):
    """Keeps a pinned dock icon when its menu entry gets a new file name."""
    try:
        r = subprocess.run(['gsettings', 'get', 'org.gnome.shell', 'favorite-apps'],
                           capture_output=True, text=True)
    except FileNotFoundError:
        return
    favs = re.findall(r"'([^']*)'", r.stdout) if r.returncode == 0 else []
    if old not in favs:
        return
    out = []
    for f in favs:
        f = new if f == old else f
        if f not in out:
            out.append(f)
    subprocess.run(['gsettings', 'set', 'org.gnome.shell', 'favorite-apps',
                    '[' + ', '.join("'%s'" % f for f in out) + ']'], capture_output=True)


def apply_dock(root, yml, exe, app_id, entries, state):
    """Gives the program its own icon in the dock instead of Bottles'. Returns the window class."""
    wm_class = window_class(root, yml, exe, app_id, state)
    flatpak = '/.var/app/%s/' % FLATPAK_ID in root
    renamed = state.setdefault('renamed', {})
    for p in entries:
        text = open(p, encoding='utf-8').read()
        if re.search(r'^StartupWMClass=', text, re.M):
            text = re.sub(r'^StartupWMClass=.*$', lambda _: 'StartupWMClass=' + wm_class, text, count=1,
                          flags=re.M)
        else:
            text = re.sub(r'^(Exec=.*)$', lambda m: m.group(1) + '\nStartupWMClass=' + wm_class, text,
                          count=1, flags=re.M)
        d, f = os.path.split(p)
        new = os.path.join(d, FLATPAK_ID + '.' + f) if flatpak and not f.startswith(FLATPAK_ID + '.') else p
        open(new, 'w', encoding='utf-8').write(text)
        if new != p:
            os.unlink(p)
            renamed[p] = new
            rename_favorite(f, os.path.basename(new))
    subprocess.run(['update-desktop-database', os.path.join(DATA, 'applications')], capture_output=True)
    return wm_class


def undo_dock_names(state):
    """Gives renamed menu entries their old file names back (before a re-install and on uninstall)."""
    for old, new in state.pop('renamed', {}).items():
        if os.path.exists(new):
            os.replace(new, old)
            rename_favorite(os.path.basename(new), os.path.basename(old))


def remove_dock(yml, state):
    undo_dock_names(state)
    app_id = state.pop('steam_app_id', None)
    if app_id and get_env_var(yml, 'SteamAppId') == app_id:
        set_env_var(yml, 'SteamAppId', None)


# ---- install / uninstall -------------------------------------------------------------

def install(root, bottle):
    bdir = os.path.join(root, 'bottles', bottle)
    yml = os.path.join(bdir, 'bottle.yml')
    state_path = os.path.join(bdir, STATE)
    state = json.load(open(state_path)) if os.path.exists(state_path) else {}
    exe = find_exe(bdir)
    program = find_program(yml)
    undo_dock_names(state)              # step 10 renames the menu entries again
    entries = []

    say('\n1. Images open in your Linux image viewer')
    system_reg = os.path.join(bdir, 'system.reg')
    text = open(system_reg, encoding='utf-8', errors='surrogateescape').read()
    if not os.path.exists(system_reg + '.bak-' + TAG):
        shutil.copy2(system_reg, system_reg + '.bak-' + TAG)
    old = state.setdefault('registry', {})
    changed = 0
    for key, name, value in image_changes():
        cur = reg_get(text, key, name)
        if cur != value:
            old.setdefault(key, cur)
            text = reg_set(text, key, value, name)
            changed += 1
    open(system_reg, 'w', encoding='utf-8', errors='surrogateescape').write(text)
    ok(('set: ' if changed else 'already set: ') + '.png .jpg .gif ' + ' '.join(HOST_EXTS) +
       ' -> Linux default app')

    say('\n2-3. Menu entry, icon, only one Toolbag at a time')
    if not program:
        warn('Toolbag is not added as a program in this bottle, skipped.')
        warn('In Bottles: open the bottle -> Programs -> "..." -> Add program -> toolbag.exe, then run this again.')
    else:
        entries = install_launcher(root, bottle, bdir, program, exe, state)

    say('\n4. Bottle settings')
    for key, label, why in (('dxvk', 'DXVK', 'DirectX 11'),
                            ('vkd3d', 'VKD3D-Proton', 'DirectX 12, Toolbag 5\'s renderer'),
                            ('dxvk_nvapi', 'DXVK-NVAPI', 'NVIDIA features (DLSS, RTX); NVIDIA only')):
        if bottle_param(yml, key) == 'true':
            ok(f'{label} is on')
        else:
            warn(f'{label} is off ({why}). In Bottles: bottle -> Settings -> Display/Components -> turn it on.')

    if os.path.exists('/proc/driver/nvidia/version'):
        say('\n5. NVIDIA device file')
        if shutil.which('nvidia-modprobe'):
            ok('the launcher creates /dev/nvidia-uvm before a start if it\'s missing')
        else:
            warn('nvidia-modprobe was not found, so the launcher can\'t create /dev/nvidia-uvm if it\'s missing.')

    if exe:
        say('\n6-7. Native file dialogs, GNOME message boxes, window fixes')
        n = apply_native(bdir, exe, state)
        ok(('set up' if n else 'already set up') + ': Open/Import/Save dialogs and message boxes are your desktop\'s own')
        ok('Toolbag comes back full size after minimize, and no empty black box stays on screen')

    say('\n8. Fast menus and popups (patched Wine runner)')
    apply_runner(root, bdir, state)

    say('\n9. GPU denoising (NVIDIA OptiX)')
    if not has_nvidia():
        ok('no NVIDIA driver: nothing to do (OptiX is NVIDIA only; CPU denoising works as before)')
    elif apply_gpu(root, bdir, state):
        ok('Toolbag can use the GPU denoiser: CUDA and OptiX bridges in ' + FIX_RUNNER +
           ' (source in src/nvcuda, src/nvoptix)')
    else:
        warn(f'needs the runner {FIX_RUNNER} from step 8, skipped. CPU denoising still works.')

    say('\n10. Toolbag\'s own icon in the dock')
    if entries:
        wm_class = apply_dock(root, yml, exe or 'toolbag.exe', 'toolbag', entries, state)
        ok(f'a running Toolbag shows its own icon, not Bottles\' (window class {wm_class})')
    else:
        warn('no menu entry (see step 2), skipped')

    json.dump(state, open(state_path, 'w'), indent=1)
    say('\nDone. Start Toolbag from the menu or the dock.')
    say('After a Bottles update, run this script again if images stop opening.')


def uninstall(root, bottle):
    bdir = os.path.join(root, 'bottles', bottle)
    state_path = os.path.join(bdir, STATE)
    state = json.load(open(state_path)) if os.path.exists(state_path) else {}
    system_reg = os.path.join(bdir, 'system.reg')
    text = open(system_reg, encoding='utf-8', errors='surrogateescape').read()
    for key, value in state.get('registry', {}).items():
        text = reg_set(text, key, value)
    open(system_reg, 'w', encoding='utf-8', errors='surrogateescape').write(text)
    ok('image file associations restored')
    remove_native(bdir, state)
    remove_gpu(root, bdir, state)
    remove_runner(root, bdir, state)
    remove_dock(os.path.join(bdir, 'bottle.yml'), state)
    uninstall_launcher(state)
    if os.path.isdir(os.path.join(DATA, TAG)):
        shutil.rmtree(os.path.join(DATA, TAG))
    if os.path.exists(state_path):
        os.unlink(state_path)
    say('\nDone.')


def main():
    global ASSUME_YES
    ap = argparse.ArgumentParser(description='Wine for Marmoset Toolbag fixes for Bottles')
    ap.add_argument('--bottle', help='bottle name (default: the one with toolbag.exe)')
    ap.add_argument('--uninstall', action='store_true')
    ap.add_argument('--yes', action='store_true', help='answer yes to questions')
    ap.add_argument('--repair', action='store_true', help=argparse.SUPPRESS)   # used by the launcher
    ap.add_argument('--quiet', action='store_true', help=argparse.SUPPRESS)
    a = ap.parse_args()
    ASSUME_YES = a.yes
    global QUIET
    QUIET = a.quiet
    if a.repair:
        if a.bottle:
            repair(find_bottles_root(), a.bottle)
        return

    say('Wine for Marmoset Toolbag')
    root = find_bottles_root()
    bottle = a.bottle
    if not bottle:
        found = find_app_bottles(root)
        if not found:
            die('no bottle with toolbag.exe found. Install Toolbag in a Bottles bottle first, or use --bottle NAME.')
        if len(found) > 1:
            die('several Toolbag bottles found: %s. Choose one with --bottle NAME.' % ', '.join(found))
        bottle = found[0]
    bdir = os.path.join(root, 'bottles', bottle)
    if not os.path.isfile(os.path.join(bdir, 'bottle.yml')):
        die(f'bottle "{bottle}" not found in {root}/bottles')
    if not a.uninstall and not find_exe(bdir):
        die(f'toolbag.exe was not found in bottle "{bottle}".')
    say(f'Bottle: {bottle}  ({root})')
    if bottle_running(bdir):
        die('Toolbag (or something else in this bottle) is running. Close it and run this again.')
    if not a.uninstall and not ask('Apply the fixes to this bottle?', True):
        say('Nothing was changed.')
        return
    (uninstall if a.uninstall else install)(root, bottle)


if __name__ == '__main__':
    main()
