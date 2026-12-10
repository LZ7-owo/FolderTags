# -*- coding: utf-8 -*-
"""
FolderTags - 为 Windows 资源管理器的文件夹添加自定义标签（轻量方案 A）

原理：
  1. 标签写入文件夹的 desktop.ini（System.Keywords 属性）→ 资源管理器“标记”列可直接显示
  2. 在 %USERPROFILE%\\FolderTags 下为每个标签建立一个子文件夹（带彩色图标），
     里面放指向真实文件夹的“目录联接”（junction），点开即可看到所有带该标签的文件夹
  3. 把 %USERPROFILE%\\FolderTags 注册为资源管理器侧边栏的固定节点（名称见 APP_NAME）
  4. 右键菜单“添加/移除标签”“编辑文件夹标签”（Win11 在“显示更多选项”里，或 Shift+F10）
  5. 在侧边栏标签视图中删除某个文件夹链接 = 移除该文件夹的这个标签（不会删除真实文件夹）

环境要求：Windows 10/11，Python 3.12+（含 tkinter），Pillow（pip install pillow）

用法：
  python foldertags.py               打开标签管理器
  python foldertags.py install       安装侧边栏节点 + 右键菜单
  python foldertags.py uninstall     卸载侧边栏节点 + 右键菜单（保留标签数据）
  python foldertags.py edit <文件夹>  弹出该文件夹的标签编辑窗口
  python foldertags.py add <文件夹> <标签...>
  python foldertags.py remove <文件夹> <标签...>
  python foldertags.py toggle <文件夹> <标签>  有则移除、无则添加（右键子菜单使用）
  python foldertags.py sync          把视图里手动删除/新增的链接同步到标签
  python foldertags.py watch         后台自动同步（install 会注册开机自启）
  python foldertags.py list          列出所有标签和文件夹
  python foldertags.py rebuild       重建侧边栏标签视图
  python foldertags.py export <文件.json>              导出标签数据
  python foldertags.py import <文件.json> [--replace]  导入（默认合并）
  python foldertags.py backup        立即备份到 %APPDATA%\\FolderTags\\backups

数据存放（与本程序文件完全分开，修改/替换本程序不会影响标签数据）：
  %APPDATA%\\FolderTags\\data.json      标签与文件夹的对应关系
  %APPDATA%\\FolderTags\\backups\\       自动备份（每次修改前，10 分钟最多一份，保留 30 份）
  每个文件夹里的 desktop.ini            标签本身也写在这里，是第二份副本
"""
import ctypes
import hashlib
import json
import os
import sys
import winreg
import _winapi

APP_NAME = "标签"
APP_DIR = os.path.join(os.environ["APPDATA"], "FolderTags")
DATA_FILE = os.path.join(APP_DIR, "data.json")
ICON_DIR = os.path.join(APP_DIR, "icons")
VIEW_ROOT = os.path.join(os.environ["USERPROFILE"], "FolderTags")
SCRIPT = os.path.realpath(__file__)

NAV_CLSID = "{6B3C5F2A-9D41-4E7B-A8C2-3F1D7E9B0A55}"
SUMMARY_FMTID = "{F29F85E0-4FF9-1068-AB91-08002B27B3D9}"  # PKEY_Keywords 所在属性集, pid 5
INVALID_CHARS = set('<>:"/\\|?*;')

# ---- 界面设置（改完重开管理器即可生效）----
UI_FONT = "Microsoft YaHei UI"   # 界面字体
UI_FONT_SIZE = 11                # 界面字号，嫌小就调大（原来是 10）

PALETTE = ["#E5534B", "#F0883E", "#E3B341", "#57AB5A", "#539BF5",
           "#986EE2", "#E275AD", "#768390"]

FILE_ATTRIBUTE_READONLY = 0x1
FILE_ATTRIBUTE_HIDDEN = 0x2
FILE_ATTRIBUTE_SYSTEM = 0x4
FILE_ATTRIBUTE_NORMAL = 0x80

from contextlib import contextmanager

INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
k32 = ctypes.WinDLL("kernel32", use_last_error=True)
shell32 = ctypes.WinDLL("shell32", use_last_error=True)
k32.GetFileAttributesW.argtypes = [ctypes.c_wchar_p]
k32.GetFileAttributesW.restype = ctypes.c_uint32
k32.SetFileAttributesW.argtypes = [ctypes.c_wchar_p, ctypes.c_uint32]
k32.SetFileAttributesW.restype = ctypes.c_int
k32.CreateFileW.argtypes = [ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32,
                            ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p]
k32.CreateFileW.restype = ctypes.c_void_p
k32.GetFinalPathNameByHandleW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32]
k32.GetFinalPathNameByHandleW.restype = ctypes.c_uint32
k32.CloseHandle.argtypes = [ctypes.c_void_p]
k32.CloseHandle.restype = ctypes.c_int
k32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p]
k32.CreateMutexW.restype = ctypes.c_void_p
k32.OpenMutexW.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_wchar_p]
k32.OpenMutexW.restype = ctypes.c_void_p
k32.FindFirstChangeNotificationW.argtypes = [ctypes.c_wchar_p, ctypes.c_int, ctypes.c_uint32]
k32.FindFirstChangeNotificationW.restype = ctypes.c_void_p
k32.FindNextChangeNotification.argtypes = [ctypes.c_void_p]
k32.FindNextChangeNotification.restype = ctypes.c_int
k32.FindCloseChangeNotification.argtypes = [ctypes.c_void_p]
k32.FindCloseChangeNotification.restype = ctypes.c_int
k32.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
k32.WaitForSingleObject.restype = ctypes.c_uint32


# ----------------------------------------------------------------- 数据层
def load_data():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, encoding="utf-8") as f:
            d = json.load(f)
    else:
        d = {}
    d.setdefault("tags", [])
    d.setdefault("folders", {})   # normcase(path) -> {"path": 原始路径, "tags": [...]}
    d.setdefault("ro_set", [])    # 由本工具加上只读属性的文件夹（normcase）
    return d


BACKUP_DIR = os.path.join(APP_DIR, "backups")
BACKUP_KEEP = 30  # 保留最近 30 份自动备份


def backup_data(tag="auto"):
    """把当前 data.json 复制一份到 backups/，文件名带时间。返回备份路径。"""
    import shutil, time
    if not os.path.exists(DATA_FILE):
        return None
    os.makedirs(BACKUP_DIR, exist_ok=True)
    if tag == "auto":
        # 10 分钟内已有自动备份就跳过，避免一次批量操作把旧备份全挤掉
        autos = sorted(f for f in os.listdir(BACKUP_DIR) if f.endswith("_auto.json"))
        if autos and time.time() - os.path.getmtime(os.path.join(BACKUP_DIR, autos[-1])) < 600:
            return None
    dst = os.path.join(BACKUP_DIR, time.strftime("data_%Y%m%d_%H%M%S") + f"_{tag}.json")
    shutil.copy2(DATA_FILE, dst)
    os.utime(dst)
    olds = sorted(f for f in os.listdir(BACKUP_DIR) if f.endswith("_auto.json"))
    for f in olds[:-BACKUP_KEEP]:
        os.remove(os.path.join(BACKUP_DIR, f))
    return dst


def save_data(d):
    os.makedirs(APP_DIR, exist_ok=True)
    backup_data()  # 每次写入前先备份旧数据
    tmp = DATA_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
    os.replace(tmp, DATA_FILE)


def norm(p):
    return os.path.normcase(os.path.abspath(p))


def tag_names(d):
    return [t["name"] for t in d["tags"]]


def get_tag(d, name):
    for t in d["tags"]:
        if t["name"].lower() == name.lower():
            return t
    return None


def validate_tag_name(name):
    name = name.strip()
    if not name:
        raise ValueError("标签名不能为空")
    if any(c in INVALID_CHARS for c in name):
        raise ValueError('标签名不能包含以下字符：< > : " / \\ | ? * ;')
    return name


def ensure_tag(d, name, color=None):
    name = validate_tag_name(name)
    t = get_tag(d, name)
    if t:
        return t
    if color is None:
        color = PALETTE[len(d["tags"]) % len(PALETTE)]
    t = {"name": name, "color": color}
    d["tags"].append(t)
    return t


# ----------------------------------------------------------------- desktop.ini 读写
def _read_ini_lines(path):
    if not os.path.exists(path):
        return []
    raw = open(path, "rb").read()
    if raw.startswith(b"\xff\xfe") or raw.startswith(b"\xfe\xff"):
        text = raw.decode("utf-16")
    else:
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw.decode("mbcs", errors="replace")
    return text.splitlines()


def _write_ini_lines(path, lines):
    if os.path.exists(path):
        k32.SetFileAttributesW(path, FILE_ATTRIBUTE_NORMAL)
    if not any(l.strip() for l in lines):
        if os.path.exists(path):
            os.remove(path)
        return False
    with open(path, "w", encoding="utf-16", newline="\r\n") as f:
        f.write("\n".join(lines) + "\n")
    k32.SetFileAttributesW(path, FILE_ATTRIBUTE_HIDDEN | FILE_ATTRIBUTE_SYSTEM)
    return True


def _ini_set(lines, section, key, value):
    """在保留其它内容的前提下设置/删除 section 下的 key（value=None 表示删除）。"""
    out, i, n = [], 0, len(lines)
    sec_hdr = "[" + section.lower() + "]"
    found_sec = False
    while i < n:
        line = lines[i]
        if line.strip().lower() == sec_hdr:
            found_sec = True
            body = []
            i += 1
            while i < n and not lines[i].strip().startswith("["):
                body.append(lines[i])
                i += 1
            body = [b for b in body if b.split("=", 1)[0].strip().lower() != key.lower()]
            if value is not None:
                body.insert(0, f"{key}={value}")
            if any(b.strip() for b in body):
                out.append(line)
                out.extend(body)
            continue
        out.append(line)
        i += 1
    if not found_sec and value is not None:
        if out and out[-1].strip():
            out.append("")
        out.append(f"[{section}]")
        out.append(f"{key}={value}")
    return out


def read_folder_tags(folder):
    lines = _read_ini_lines(os.path.join(folder, "desktop.ini"))
    in_sec = False
    for line in lines:
        s = line.strip()
        if s.startswith("["):
            in_sec = s.lower() == "[" + SUMMARY_FMTID.lower() + "]"
            continue
        if in_sec and "=" in s:
            k, v = s.split("=", 1)
            if k.strip().lower() == "prop5":
                v = v.split(",", 1)[1] if "," in v else v
                return [x.strip() for x in v.split(";") if x.strip()]
    return []


def notify(path):
    SHCNE_UPDATEDIR, SHCNE_UPDATEITEM, SHCNF_PATHW = 0x1000, 0x2000, 0x5
    shell32.SHChangeNotify(SHCNE_UPDATEITEM, SHCNF_PATHW, ctypes.c_wchar_p(path), None)
    parent = os.path.dirname(path.rstrip("\\"))
    if parent:
        shell32.SHChangeNotify(SHCNE_UPDATEDIR, SHCNF_PATHW, ctypes.c_wchar_p(parent), None)


def write_folder_tags(d, folder, tags):
    ini = os.path.join(folder, "desktop.ini")
    lines = _read_ini_lines(ini)
    value = ("31," + ";".join(tags)) if tags else None
    lines = _ini_set(lines, SUMMARY_FMTID, "Prop5", value)
    exists = _write_ini_lines(ini, lines)
    key = norm(folder)
    attrs = k32.GetFileAttributesW(folder)
    if exists:
        # 文件夹带只读/系统属性时，资源管理器才会读取 desktop.ini
        if not attrs & (FILE_ATTRIBUTE_READONLY | FILE_ATTRIBUTE_SYSTEM):
            k32.SetFileAttributesW(folder, attrs | FILE_ATTRIBUTE_READONLY)
            if key not in d["ro_set"]:
                d["ro_set"].append(key)
    elif key in d["ro_set"]:
        k32.SetFileAttributesW(folder, attrs & ~FILE_ATTRIBUTE_READONLY)
        d["ro_set"].remove(key)
    notify(folder)


# ----------------------------------------------------------------- 标签操作
def set_folder_tags(d, folder, tags, rebuild=True):
    folder = os.path.abspath(folder)
    if not os.path.isdir(folder):
        raise ValueError(f"文件夹不存在：{folder}")
    if norm(folder).startswith(norm(VIEW_ROOT)):
        raise ValueError("不能给标签视图目录本身打标签")
    clean = []
    for t in tags:
        tag = ensure_tag(d, t)
        if tag["name"] not in clean:
            clean.append(tag["name"])
    write_folder_tags(d, folder, clean)
    key = norm(folder)
    if clean:
        d["folders"][key] = {"path": folder, "tags": clean}
    else:
        d["folders"].pop(key, None)
    save_data(d)
    if rebuild:
        rebuild_view(d)


def folder_tags(d, folder):
    rec = d["folders"].get(norm(folder))
    if rec:
        return list(rec["tags"])
    return read_folder_tags(folder)


def rename_tag(d, old, new):
    new = validate_tag_name(new)
    t = get_tag(d, old)
    if not t:
        return
    other = get_tag(d, new)
    if other and other is not t:
        raise ValueError(f"标签“{new}”已存在")
    t["name"] = new
    for rec in list(d["folders"].values()):
        if old in rec["tags"]:
            rec["tags"] = [new if x == old else x for x in rec["tags"]]
            if os.path.isdir(rec["path"]):
                write_folder_tags(d, rec["path"], rec["tags"])
    save_data(d)
    rebuild_view(d)


def delete_tag(d, name):
    d["tags"] = [t for t in d["tags"] if t["name"] != name]
    for key, rec in list(d["folders"].items()):
        if name in rec["tags"]:
            rec["tags"].remove(name)
            if os.path.isdir(rec["path"]):
                write_folder_tags(d, rec["path"], rec["tags"])
            if not rec["tags"]:
                d["folders"].pop(key)
    save_data(d)
    rebuild_view(d)


def export_data(path):
    """导出“标签 ↔ 文件夹”对应关系到一个独立的 JSON 文件。"""
    d = load_data()
    out = {
        "format": "FolderTags-export",
        "version": 1,
        "tags": d["tags"],
        "folders": [{"path": r["path"], "tags": r["tags"]}
                    for r in sorted(d["folders"].values(), key=lambda r: r["path"].lower())],
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    return len(out["tags"]), len(out["folders"])


def import_data(path, mode="merge"):
    """
    从导出文件恢复。
      mode="merge"   合并：保留现有标签，文件夹的标签取并集（默认，最安全）
      mode="replace" 替换：先清空现有标签，再按文件内容恢复
    同时把标签重新写回每个文件夹的 desktop.ini，并重建侧边栏视图。
    返回 (成功数, 跳过的不存在文件夹列表)。
    """
    with open(path, encoding="utf-8") as f:
        src = json.load(f)
    if "folders" not in src or "tags" not in src:
        raise ValueError("不是有效的标签数据文件")
    folders = src["folders"]
    if isinstance(folders, dict):  # 兼容直接拿 data.json / 备份文件来导入
        folders = list(folders.values())

    backup_data("before_import")
    d = load_data()
    if mode == "replace":
        for rec in list(d["folders"].values()):
            if os.path.isdir(rec["path"]):
                write_folder_tags(d, rec["path"], [])
        d["folders"], d["tags"] = {}, []
    for t in src["tags"]:
        tag = ensure_tag(d, t["name"], t.get("color"))
        if t.get("color"):
            tag["color"] = t["color"]

    ok, missing = 0, []
    for rec in folders:
        p = rec["path"]
        if not os.path.isdir(p):
            missing.append(p)
            continue
        tags = list(rec["tags"])
        if mode == "merge":
            for t in folder_tags(d, p):
                if t not in tags:
                    tags.append(t)
        set_folder_tags(d, p, tags, rebuild=False)
        ok += 1
    save_data(d)
    rebuild_view(d)
    return ok, missing


def folders_with_tag(d, name):
    return sorted((r["path"] for r in d["folders"].values() if name in r["tags"]),
                  key=lambda p: p.lower())


# ----------------------------------------------------------------- 图标
def _icon_path(name):
    return os.path.join(ICON_DIR, hashlib.md5(name.encode("utf-8")).hexdigest()[:12] + ".ico")


def make_dot_image(color, size=64):
    from PIL import Image, ImageDraw
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    dr = ImageDraw.Draw(img)
    m = size * 0.14
    dr.ellipse([m, m, size - m, size - m], fill=color)
    return img


def make_tag_icon(color, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    make_dot_image(color, 256).save(path, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (256, 256)])


def make_root_icon(path):
    from PIL import Image, ImageDraw
    s = 256
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    dr = ImageDraw.Draw(img)
    pts = [(28, 70), (150, 70), (228, 128), (150, 186), (28, 186)]
    dr.polygon(pts, fill="#539BF5")
    dr.ellipse([58, 112, 90, 144], fill=(255, 255, 255, 255))
    img = img.rotate(-30, resample=Image.BICUBIC, center=(128, 128))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img.save(path, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (256, 256)])


ROOT_ICON = os.path.join(ICON_DIR, "root.ico")


# ----------------------------------------------------------------- 侧边栏视图（联接）
def _set_folder_icon(folder, ico):
    ini = os.path.join(folder, "desktop.ini")
    lines = _read_ini_lines(ini)
    lines = _ini_set(lines, ".ShellClassInfo", "IconResource", f"{ico},0")
    _write_ini_lines(ini, lines)
    a = k32.GetFileAttributesW(folder)
    k32.SetFileAttributesW(folder, a | FILE_ATTRIBUTE_READONLY)


def _clear_tag_dir(path):
    """只删除联接本身，绝不递归删除真实内容。"""
    for name in os.listdir(path):
        p = os.path.join(path, name)
        if os.path.isjunction(p):
            os.rmdir(p)  # 对联接调用 rmdir 只移除链接，不影响目标文件夹


@contextmanager
def _view_lock(timeout=10.0):
    """进程间文件锁，防止重建视图与后台同步并发冲突。"""
    import time
    os.makedirs(APP_DIR, exist_ok=True)
    fd = None
    deadline = time.time() + timeout
    while True:
        try:
            fd = os.open(VIEW_LOCK_FILE, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            break
        except FileExistsError:
            try:
                if time.time() - os.path.getmtime(VIEW_LOCK_FILE) > 60:
                    os.remove(VIEW_LOCK_FILE)  # 清理异常退出留下的锁
                    continue
            except OSError:
                pass
            if time.time() >= deadline:
                raise TimeoutError("获取视图锁超时")
            time.sleep(0.05)
    try:
        yield
    finally:
        if fd is not None:
            os.close(fd)
        try:
            os.remove(VIEW_LOCK_FILE)
        except OSError:
            pass


def rebuild_view(d=None):
    """重建视图并记录基线；未传入内存数据时先同步视图里手动删除/新增的链接。"""
    if d is None:
        sync_view_changes()
        d = load_data()
    with _view_lock():
        missing = _rebuild_view_contents(d)
        _write_view_state(scan_view())
    if is_installed():
        _install_tag_submenus(d)
    return missing


def _rebuild_view_contents(d=None):
    d = d or load_data()
    os.makedirs(VIEW_ROOT, exist_ok=True)
    if not os.path.exists(ROOT_ICON):
        make_root_icon(ROOT_ICON)
    _set_folder_icon(VIEW_ROOT, ROOT_ICON)

    wanted = {t["name"]: t for t in d["tags"]}
    # 清理不再存在的标签目录
    for name in os.listdir(VIEW_ROOT):
        p = os.path.join(VIEW_ROOT, name)
        if name.lower() == "desktop.ini" or not os.path.isdir(p) or os.path.isjunction(p):
            continue
        _clear_tag_dir(p)
        if name not in wanted:
            ini = os.path.join(p, "desktop.ini")
            if os.path.exists(ini):
                k32.SetFileAttributesW(ini, FILE_ATTRIBUTE_NORMAL)
                os.remove(ini)
            k32.SetFileAttributesW(p, FILE_ATTRIBUTE_NORMAL)
            try:
                os.rmdir(p)
            except OSError:
                pass  # 目录里有用户自己放的东西，保留

    missing = []
    for name, t in wanted.items():
        tdir = os.path.join(VIEW_ROOT, name)
        os.makedirs(tdir, exist_ok=True)
        ico = _icon_path(name + "|" + t["color"])
        if not os.path.exists(ico):
            make_tag_icon(t["color"], ico)
        _set_folder_icon(tdir, ico)
        used = set()
        for target in folders_with_tag(d, name):
            if not os.path.isdir(target):
                missing.append(target)
                continue
            base = os.path.basename(target.rstrip("\\")) or target[0] + "盘"
            link_name = base
            if link_name.lower() in used:
                parent = os.path.basename(os.path.dirname(target.rstrip("\\"))) or target[0]
                link_name = f"{base} ({parent})"
                i = 2
                while link_name.lower() in used:
                    link_name = f"{base} ({parent} {i})"
                    i += 1
            used.add(link_name.lower())
            try:
                _winapi.CreateJunction(target, os.path.join(tdir, link_name))
            except OSError as e:
                missing.append(f"{target}  ({e})")
        notify(tdir)
    shell32.SHChangeNotify(0x08000000, 0, None, None)  # SHCNE_ASSOCCHANGED 刷新图标
    notify(VIEW_ROOT)
    return missing


# ----------------------------------------------------------------- 视图同步
# 视图里的联接发生变化（例如在资源管理器中删除/复制）时，后台监视程序据此更新标签。
VIEW_STATE_FILE = os.path.join(APP_DIR, "view.json")
VIEW_LOCK_FILE = os.path.join(APP_DIR, "rebuild.lock")
WATCHER_LOG_FILE = os.path.join(APP_DIR, "watcher.log")
WATCHER_MUTEX = "Local\\FolderTagsWatcher"
FILE_NOTIFY_CHANGE_DIR_NAME = 0x00000002
SYNCHRONIZE = 0x00100000


def _log_watcher(msg):
    import time
    try:
        os.makedirs(APP_DIR, exist_ok=True)
        if os.path.exists(WATCHER_LOG_FILE) and os.path.getsize(WATCHER_LOG_FILE) > 256 * 1024:
            os.replace(WATCHER_LOG_FILE, WATCHER_LOG_FILE + ".old")
        with open(WATCHER_LOG_FILE, "a", encoding="utf-8") as f:
            f.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}\n")
    except OSError:
        pass


def _junction_target(path):
    """读取目录联接指向的真实路径；目标不存在时退回 os.readlink。"""
    if not os.path.isjunction(path):
        return None
    h = k32.CreateFileW(path, 0, 7, None, 3, 0x02000000, None)  # OPEN_EXISTING | BACKUP_SEMANTICS
    if h and h != INVALID_HANDLE_VALUE:
        try:
            buf = ctypes.create_unicode_buffer(32768)
            n = k32.GetFinalPathNameByHandleW(h, buf, len(buf), 0)
            if n:
                p = buf.value
                if p.startswith("\\\\?\\UNC\\"):
                    p = "\\\\" + p[8:]
                elif p.startswith("\\\\?\\"):
                    p = p[4:]
                return os.path.normpath(p)
        finally:
            k32.CloseHandle(h)
    try:
        p = os.readlink(path)
        if p.startswith("\\\\?\\UNC\\"):
            p = "\\\\" + p[8:]
        elif p.startswith("\\\\?\\"):
            p = p[4:]
        return os.path.normpath(p)
    except OSError:
        return None


def resolve_view_folder(path):
    """右键作用在标签视图的联接上时，改为操作真实文件夹。"""
    p = os.path.abspath(path.strip('"'))
    if norm(p).startswith(norm(VIEW_ROOT) + os.sep) and os.path.isjunction(p):
        return _junction_target(p) or p
    return p


def scan_view():
    """返回 {相对路径: 真实文件夹路径}，只读取标签目录第一层的联接。"""
    result = {}
    if not os.path.isdir(VIEW_ROOT):
        return result
    for tag in os.listdir(VIEW_ROOT):
        tdir = os.path.join(VIEW_ROOT, tag)
        if not os.path.isdir(tdir) or os.path.isjunction(tdir):
            continue
        try:
            names = os.listdir(tdir)
        except OSError:
            continue
        for name in names:
            p = os.path.join(tdir, name)
            if os.path.isjunction(p):
                target = _junction_target(p)
                if target:
                    result[os.path.join(tag, name)] = target
    return result


def _read_view_state():
    try:
        with open(VIEW_STATE_FILE, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _write_view_state(state):
    os.makedirs(APP_DIR, exist_ok=True)
    tmp = VIEW_STATE_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
    os.replace(tmp, VIEW_STATE_FILE)


def sync_view_changes():
    """
    把资源管理器里对联接的删除/复制/移动同步为标签的移除/添加。
    持锁执行，避免与重建视图竞争；同步完成后只更新基线与受影响项，不闪烁重建整个视图。
    """
    new_tags_created = False
    changes = []
    try:
        with _view_lock(timeout=2.0):
            old = _read_view_state()
            cur = scan_view()
            if old is None:  # 第一次运行只建立基线，不把现状误判成用户操作
                _write_view_state(cur)
                return []
            if old == cur:
                return []

            def assignments(state):
                a = {}
                for rel, target in state.items():
                    a.setdefault(norm(target), {"path": target, "tags": set()})["tags"].add(rel.split(os.sep)[0])
                return a

            before, after = assignments(old), assignments(cur)
            d = load_data()
            for key in set(before) | set(after):
                old_tags = before.get(key, {}).get("tags", set())
                new_tags = after.get(key, {}).get("tags", set())
                if old_tags == new_tags:
                    continue  # 仅重命名了链接
                target = after.get(key, before.get(key))["path"]
                if norm(target).startswith(norm(VIEW_ROOT)):
                    continue
                exists = os.path.isdir(target)
                tags = folder_tags(d, target) if exists else list(d["folders"].get(key, {}).get("tags", []))
                original = list(tags)
                for t in old_tags - new_tags:
                    matched = [x for x in tags if x.lower() == t.lower()]
                    for m in matched:
                        tags.remove(m)
                        changes.append(f"{target}：移除 {m}")
                if exists:
                    for t in new_tags - old_tags:
                        if not any(x.lower() == t.lower() for x in tags):
                            existed_tag = get_tag(d, t) is not None
                            tag_obj = ensure_tag(d, t)
                            if not existed_tag:
                                new_tags_created = True
                            tags.append(tag_obj["name"])
                            changes.append(f"{target}：添加 {tag_obj['name']}")
                if tags != original:
                    if exists:
                        write_folder_tags(d, target, tags)
                    if tags:
                        d["folders"][key] = {"path": target, "tags": tags}
                    else:
                        d["folders"].pop(key, None)

            if changes:
                save_data(d)
                if new_tags_created:
                    # 仅给新出现的标签目录补上图标，不清空已有联接
                    for t in d["tags"]:
                        tdir = os.path.join(VIEW_ROOT, t["name"])
                        if os.path.isdir(tdir):
                            ico = _icon_path(t["name"] + "|" + t["color"])
                            if not os.path.exists(ico):
                                make_tag_icon(t["color"], ico)
                            _set_folder_icon(tdir, ico)
                _write_view_state(cur)
            else:
                _write_view_state(cur)
    except TimeoutError:
        return []
    if new_tags_created and is_installed():
        _install_tag_submenus(load_data())
    return changes


def is_watcher_running():
    """检查后台同步进程是否正在运行。"""
    h = k32.OpenMutexW(SYNCHRONIZE, False, WATCHER_MUTEX)
    if h:
        k32.CloseHandle(h)
        return True
    return False


def watch_view(once=False):
    """纯事件驱动的后台监听：仅在视图目录发生增删改时同步，空闲时零扫盘；卸载后自动退出。"""
    import time, traceback
    mutex = None
    if not once:
        mutex = k32.CreateMutexW(None, False, WATCHER_MUTEX)
        if not mutex or ctypes.get_last_error() == 183:  # ERROR_ALREADY_EXISTS
            if mutex:
                k32.CloseHandle(mutex)
            return

    def _safe_sync():
        try:
            sync_view_changes()
        except Exception:
            _log_watcher("sync error:\n" + traceback.format_exc())

    if once:
        _safe_sync()
        return

    notif = None
    need_sync = True  # 启动或重连监听后先对齐一次
    try:
        while is_installed():
            if notif is None and os.path.isdir(VIEW_ROOT):
                # 先注册监听再同步，避免启动瞬间发生的变更漏掉
                h = k32.FindFirstChangeNotificationW(VIEW_ROOT, True, FILE_NOTIFY_CHANGE_DIR_NAME)
                if h and h != INVALID_HANDLE_VALUE:
                    notif = h
                    need_sync = True

            if need_sync:
                _safe_sync()
                need_sync = False

            if notif is not None:
                # 30 秒超时仅用于检查是否已卸载；超时唤醒不扫盘、不写锁文件
                r = k32.WaitForSingleObject(notif, 30000)
                if r == 0:  # WAIT_OBJECT_0：目录内确实有增删/重命名事件
                    time.sleep(0.2)  # 合并批量删除等连续事件
                    # 先重置通知再同步，避免同步期间的新变更被漏掉
                    while True:
                        if not k32.FindNextChangeNotification(notif):
                            k32.FindCloseChangeNotification(notif)
                            notif = None
                            break
                        # 排干短时间内堆积的重复信号
                        if k32.WaitForSingleObject(notif, 0) != 0:
                            break
                    need_sync = True
                elif r != 0x102:  # 非 WAIT_TIMEOUT，句柄异常则重连
                    k32.FindCloseChangeNotification(notif)
                    notif = None
                    time.sleep(2.0)
            else:
                time.sleep(5.0)
    finally:
        if notif is not None:
            k32.FindCloseChangeNotification(notif)
        if mutex:
            k32.CloseHandle(mutex)


def ensure_watcher():
    """以独立无窗口进程启动后台监视程序；已在运行时直接跳过。"""
    import subprocess
    if is_watcher_running():
        return True
    exe = _pythonw()
    # pythonw 为 GUI 程序，用 DETACHED_PROCESS 脱离父控制台；退回 python.exe 时用 CREATE_NO_WINDOW
    flags = 0x00000200 | (0x00000008 if exe.lower().endswith("pythonw.exe") else 0x08000000)
    try:
        subprocess.Popen([exe, SCRIPT, "watch"], stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         creationflags=flags, close_fds=True)
        return True
    except OSError as e:
        _log_watcher(f"spawn watcher failed: {e}")
        return False


# ----------------------------------------------------------------- 安装 / 卸载
def _pythonw():
    exe = sys.executable
    w = os.path.join(os.path.dirname(exe), "pythonw.exe")
    return w if os.path.exists(w) else exe


def _set(root, path, name, value, typ=winreg.REG_SZ):
    with winreg.CreateKeyEx(root, path, 0, winreg.KEY_WRITE) as k:
        winreg.SetValueEx(k, name, 0, typ, value)


def _delete_tree(root, path):
    try:
        with winreg.OpenKey(root, path, 0, winreg.KEY_ALL_ACCESS) as k:
            while True:
                try:
                    sub = winreg.EnumKey(k, 0)
                except OSError:
                    break
                _delete_tree(root, path + "\\" + sub)
        winreg.DeleteKey(root, path)
    except FileNotFoundError:
        pass


def _install_tag_submenus(d):
    """注册“添加/移除标签”级联菜单；标签增删改名后会自动刷新。"""
    H = winreg.HKEY_CURRENT_USER
    cmd = f'"{_pythonw()}" "{SCRIPT}"'
    roots = [(r"Software\Classes\Directory\shell\FolderTagsTags", "%1"),
             (r"Software\Classes\Directory\Background\shell\FolderTagsTags", "%V")]
    for root_key, arg in roots:
        shell_key = root_key + r"\shell"
        _delete_tree(H, shell_key)
        _set(H, root_key, "MUIVerb", "添加/移除标签")
        _set(H, root_key, "Icon", ROOT_ICON)
        _set(H, root_key, "SubCommands", "")
        for i, t in enumerate(d["tags"]):
            key = shell_key + rf"\Tag{i:02d}"
            _set(H, key, "MUIVerb", t["name"])
            _set(H, key + r"\command", "", f'{cmd} toggle "{arg}" "{t["name"]}"')
        key = shell_key + r"\Edit"
        _set(H, key, "MUIVerb", "编辑标签…")
        _set(H, key + r"\command", "", f'{cmd} edit "{arg}"')


def install():
    sync_view_changes()
    d = load_data()
    if not d["tags"]:
        for n in ["Code", "Project", "Source", "Video"]:
            ensure_tag(d, n)
        save_data(d)
    rebuild_view(d)

    H = winreg.HKEY_CURRENT_USER
    base = rf"Software\Classes\CLSID\{NAV_CLSID}"
    _set(H, base, "", APP_NAME)
    _set(H, base, "System.IsPinnedToNameSpaceTree", 1, winreg.REG_DWORD)
    _set(H, base, "SortOrderIndex", 0x42, winreg.REG_DWORD)
    _set(H, base + r"\DefaultIcon", "", f"{ROOT_ICON},0")
    _set(H, base + r"\InProcServer32", "", r"%SystemRoot%\system32\shell32.dll", winreg.REG_EXPAND_SZ)
    _set(H, base + r"\Instance", "CLSID", "{0E5AAE11-A475-4c5b-AB00-C66DE400274E}")
    _set(H, base + r"\Instance\InitPropertyBag", "Attributes", 0x11, winreg.REG_DWORD)
    _set(H, base + r"\Instance\InitPropertyBag", "TargetFolderPath", VIEW_ROOT, winreg.REG_EXPAND_SZ)
    _set(H, base + r"\ShellFolder", "FolderValueFlags", 0x28, winreg.REG_DWORD)
    _set(H, base + r"\ShellFolder", "Attributes", 0xF080004D, winreg.REG_DWORD)
    _set(H, rf"Software\Microsoft\Windows\CurrentVersion\Explorer\Desktop\NameSpace\{NAV_CLSID}", "", APP_NAME)
    _set(H, r"Software\Microsoft\Windows\CurrentVersion\Explorer\HideDesktopIcons\NewStartPanel",
         NAV_CLSID, 1, winreg.REG_DWORD)

    cmd = f'"{_pythonw()}" "{SCRIPT}"'
    for key, arg in [(r"Software\Classes\Directory\shell\FolderTags", "%1"),
                     (r"Software\Classes\Directory\Background\shell\FolderTags", "%V")]:
        _set(H, key, "MUIVerb", "编辑文件夹标签")
        _set(H, key, "Icon", ROOT_ICON)
        _set(H, key, "MultiSelectModel", "Single")
        _set(H, key + r"\command", "", f'{cmd} edit "{arg}"')
    key = r"Software\Classes\Directory\Background\shell\FolderTagsManager"
    _set(H, key, "MUIVerb", "打开标签管理器")
    _set(H, key, "Icon", ROOT_ICON)
    _set(H, key + r"\command", "", cmd)
    _install_tag_submenus(d)
    # 登录后自动启动轻量后台监视：在标签视图中删除/复制联接即同步标签。
    _set(H, r"Software\Microsoft\Windows\CurrentVersion\Run", "FolderTags",
         f'"{_pythonw()}" "{SCRIPT}" watch')

    shell32.SHChangeNotify(0x08000000, 0, None, None)
    ensure_watcher()
    print("安装完成：")
    print(f"  侧边栏节点：{APP_NAME} -> {VIEW_ROOT}")
    print("  右键菜单：文件夹右键 -> 显示更多选项 -> 添加/移除标签")
    print("  标签视图中删除链接 = 移除对应标签（不会删除真实文件夹）")
    print("  若侧边栏未出现，请关闭所有资源管理器窗口后重新打开。")


def uninstall():
    H = winreg.HKEY_CURRENT_USER
    _delete_tree(H, rf"Software\Classes\CLSID\{NAV_CLSID}")
    _delete_tree(H, rf"Software\Microsoft\Windows\CurrentVersion\Explorer\Desktop\NameSpace\{NAV_CLSID}")
    try:
        with winreg.OpenKey(H, r"Software\Microsoft\Windows\CurrentVersion\Explorer\HideDesktopIcons\NewStartPanel",
                            0, winreg.KEY_WRITE) as k:
            winreg.DeleteValue(k, NAV_CLSID)
    except FileNotFoundError:
        pass
    for k in [r"Software\Classes\Directory\shell\FolderTags",
              r"Software\Classes\Directory\shell\FolderTagsTags",
              r"Software\Classes\Directory\Background\shell\FolderTags",
              r"Software\Classes\Directory\Background\shell\FolderTagsTags",
              r"Software\Classes\Directory\Background\shell\FolderTagsManager"]:
        _delete_tree(H, k)
    try:
        with winreg.OpenKey(H, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_WRITE) as k:
            winreg.DeleteValue(k, "FolderTags")
    except FileNotFoundError:
        pass
    shell32.SHChangeNotify(0x08000000, 0, None, None)
    print("已卸载侧边栏节点和右键菜单。标签数据与 desktop.ini 中的标签均保留。")


def is_installed():
    try:
        winreg.OpenKey(winreg.HKEY_CURRENT_USER, rf"Software\Classes\CLSID\{NAV_CLSID}").Close()
        return True
    except FileNotFoundError:
        return False


# ----------------------------------------------------------------- GUI
def _dpi_aware():
    """必须在创建 Tk 窗口之前调用，否则高分屏下字体会发虚或偏小。"""
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def _tk_setup(root):
    root.tk.call("tk", "scaling", root.winfo_fpixels("1i") / 72.0)
    from tkinter import font, ttk
    for f in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkTooltipFont"):
        font.nametofont(f).configure(family=UI_FONT, size=UI_FONT_SIZE)
    font.nametofont("TkHeadingFont").configure(family=UI_FONT, size=UI_FONT_SIZE, weight="bold")
    # 列表行高跟随字体大小，避免字变大后行与行挤在一起
    line = font.nametofont("TkDefaultFont").metrics("linespace")
    style = ttk.Style(root)
    style.configure("Treeview", rowheight=int(line * 1.6))
    style.configure("TButton", padding=(8, 3))
    if os.path.exists(ROOT_ICON):
        try:
            root.iconbitmap(ROOT_ICON)
        except Exception:
            pass


_img_cache = {}


def dot_photo(color, size=None):
    from PIL import ImageTk
    if size is None:
        size = round(UI_FONT_SIZE * 1.5)  # 彩色圆点随字号一起放大
    key = (color, size)
    if key not in _img_cache:
        _img_cache[key] = ImageTk.PhotoImage(make_dot_image(color, 64).resize((size, size)))
    return _img_cache[key]


def edit_dialog(folder, parent=None, on_save=None):
    import tkinter as tk
    from tkinter import ttk, messagebox

    sync_view_changes()
    if is_installed():
        ensure_watcher()
    d = load_data()
    current = folder_tags(d, folder)
    for t in current:  # desktop.ini 里已有但未登记的标签
        ensure_tag(d, t)

    own = parent is None
    if own:
        _dpi_aware()
    win = tk.Tk() if own else tk.Toplevel(parent)
    if own:
        _tk_setup(win)
    win.title(f"编辑标签 - {os.path.basename(folder.rstrip(chr(92))) or folder}")
    win.resizable(False, False)
    frm = ttk.Frame(win, padding=14)
    frm.pack(fill="both", expand=True)
    ttk.Label(frm, text=folder, foreground="#666").pack(anchor="w", pady=(0, 8))

    box = ttk.Frame(frm)
    box.pack(fill="x")
    vars_ = {}

    def render():
        for w in box.winfo_children():
            w.destroy()
        for i, t in enumerate(d["tags"]):
            v = vars_.setdefault(t["name"], tk.BooleanVar(value=t["name"] in current))
            cb = ttk.Checkbutton(box, text=" " + t["name"], variable=v,
                                 image=dot_photo(t["color"]), compound="left")
            cb.grid(row=i // 3, column=i % 3, sticky="w", padx=(0, 18), pady=3)

    render()

    row = ttk.Frame(frm)
    row.pack(fill="x", pady=(10, 0))
    ent = ttk.Entry(row, width=22)
    ent.pack(side="left")

    def add_tag(_=None):
        try:
            t = ensure_tag(d, ent.get())
        except ValueError as e:
            messagebox.showwarning(APP_NAME, str(e), parent=win)
            return
        vars_.setdefault(t["name"], tk.BooleanVar()).set(True)
        ent.delete(0, "end")
        render()

    ent.bind("<Return>", add_tag)
    ttk.Button(row, text="新建标签", command=add_tag).pack(side="left", padx=6)

    def save():
        tags = [t["name"] for t in d["tags"] if vars_.get(t["name"]) and vars_[t["name"]].get()]
        try:
            save_data(d)
            set_folder_tags(d, folder, tags)
        except Exception as e:
            messagebox.showerror(APP_NAME, str(e), parent=win)
            return
        if on_save:
            on_save()
        win.destroy()

    btns = ttk.Frame(frm)
    btns.pack(fill="x", pady=(14, 0))
    ttk.Button(btns, text="取消", command=win.destroy).pack(side="right")
    ttk.Button(btns, text="保存", command=save).pack(side="right", padx=6)
    win.bind("<Escape>", lambda e: win.destroy())
    ent.focus_set()
    if own:
        win.mainloop()
    else:
        win.transient(parent)
        win.grab_set()


def manager():
    import tkinter as tk
    from tkinter import ttk, messagebox, simpledialog, filedialog, colorchooser

    _dpi_aware()
    root = tk.Tk()
    if not os.path.exists(ROOT_ICON):
        make_root_icon(ROOT_ICON)
    _tk_setup(root)
    root.title("文件夹标签管理器")
    s = UI_FONT_SIZE / 10  # 窗口和列宽按字号等比放大
    root.geometry(f"{int(1100 * s)}x{int(620 * s)}")

    if is_installed():
        ensure_watcher()
    sync_view_changes()
    state = {"d": load_data()}
    pan = ttk.PanedWindow(root, orient="horizontal")
    pan.pack(fill="both", expand=True, padx=10, pady=10)

    # 左侧：标签列表
    left = ttk.Frame(pan, width=int(250 * s))
    pan.add(left, weight=1)
    ttk.Label(left, text="标签").pack(anchor="w")
    tags_tv = ttk.Treeview(left, show="tree", selectmode="browse")
    tags_tv.pack(fill="both", expand=True, pady=4)
    lb = ttk.Frame(left)
    lb.pack(fill="x")

    # 右侧：文件夹列表
    right = ttk.Frame(pan)
    pan.add(right, weight=4)
    title = ttk.Label(right, text="全部文件夹")
    title.pack(anchor="w")
    cols = ("tags", "path")
    ftv = ttk.Treeview(right, columns=cols, show="tree headings", selectmode="extended")
    ftv.heading("#0", text="名称")
    ftv.heading("tags", text="标签")
    ftv.heading("path", text="路径")
    ftv.column("#0", width=int(200 * s))
    ftv.column("tags", width=int(200 * s))
    ftv.column("path", width=int(460 * s))
    ftv.pack(fill="both", expand=True, pady=4)
    rb = ttk.Frame(right)
    rb.pack(fill="x")

    status = ttk.Label(root, anchor="w", foreground="#666")
    status.pack(fill="x", padx=10, pady=(0, 8))

    def sel_tag():
        s = tags_tv.selection()
        return None if not s or s[0] == "__all__" else s[0]

    def refresh_tags(keep=None):
        sync_view_changes()
        d = state["d"] = load_data()
        tags_tv.delete(*tags_tv.get_children())
        tags_tv.insert("", "end", iid="__all__", text=f"  全部 ({len(d['folders'])})")
        for t in d["tags"]:
            n = len(folders_with_tag(d, t["name"]))
            tags_tv.insert("", "end", iid=t["name"], text=f"  {t['name']} ({n})",
                           image=dot_photo(t["color"]))
        target = keep if keep and tags_tv.exists(keep) else "__all__"
        tags_tv.selection_set(target)
        refresh_folders()
        status.config(text=f"侧边栏集成：{'已安装' if is_installed() else '未安装'}    "
                           f"后台同步：{'运行中' if is_watcher_running() else '未运行'}    "
                           f"标签视图目录：{VIEW_ROOT}")

    def refresh_folders(_=None):
        d = state["d"]
        t = sel_tag()
        ftv.delete(*ftv.get_children())
        recs = sorted(d["folders"].values(), key=lambda r: r["path"].lower())
        if t:
            recs = [r for r in recs if t in r["tags"]]
        title.config(text=f"标签“{t}”下的文件夹" if t else "全部文件夹")
        for r in recs:
            name = os.path.basename(r["path"].rstrip("\\")) or r["path"]
            mark = "" if os.path.isdir(r["path"]) else "  [不存在]"
            ftv.insert("", "end", iid=r["path"], text=name + mark,
                       values=("、".join(r["tags"]), r["path"]))

    tags_tv.bind("<<TreeviewSelect>>", refresh_folders)

    # ---- 标签操作
    def _fresh_data():
        sync_view_changes()
        state["d"] = load_data()
        return state["d"]

    def new_tag():
        name = simpledialog.askstring(APP_NAME, "新标签名称：", parent=root)
        if not name:
            return
        d = _fresh_data()
        try:
            ensure_tag(d, name)
        except ValueError as e:
            return messagebox.showwarning(APP_NAME, str(e))
        save_data(d)
        rebuild_view(d)
        refresh_tags(validate_tag_name(name))

    def ren_tag():
        t = sel_tag()
        if not t:
            return
        new = simpledialog.askstring(APP_NAME, "重命名为：", initialvalue=t, parent=root)
        if not new or new == t:
            return
        try:
            rename_tag(_fresh_data(), t, new)
        except ValueError as e:
            return messagebox.showwarning(APP_NAME, str(e))
        refresh_tags(new)

    def color_tag():
        t = sel_tag()
        if not t:
            return
        d = _fresh_data()
        tag = get_tag(d, t)
        if not tag:
            return refresh_tags()
        c = colorchooser.askcolor(tag["color"], parent=root)[1]
        if c:
            tag["color"] = c.upper()
            save_data(d)
            rebuild_view(d)
            refresh_tags(t)

    def del_tag():
        t = sel_tag()
        if not t:
            return
        d = _fresh_data()
        n = len(folders_with_tag(d, t))
        if messagebox.askyesno(APP_NAME, f"删除标签“{t}”？\n会从 {n} 个文件夹上移除该标签（不会删除文件夹本身）。"):
            delete_tag(d, t)
            refresh_tags()

    # 2x2 排列，字号变大也不会被挤掉
    for i, (txt, fn) in enumerate([("新建", new_tag), ("重命名", ren_tag), ("颜色", color_tag), ("删除", del_tag)]):
        ttk.Button(lb, text=txt, command=fn).grid(row=i // 2, column=i % 2, sticky="ew", padx=2, pady=2)
    lb.columnconfigure(0, weight=1)
    lb.columnconfigure(1, weight=1)

    # ---- 文件夹操作
    def add_folder():
        p = filedialog.askdirectory(parent=root, title="选择要打标签的文件夹")
        if not p:
            return
        p = os.path.normpath(p)
        t = sel_tag()
        if t:
            d = _fresh_data()
            tags = folder_tags(d, p)
            if t not in tags:
                tags.append(t)
            try:
                set_folder_tags(d, p, tags)
            except ValueError as e:
                return messagebox.showwarning(APP_NAME, str(e))
            refresh_tags(t)
        else:
            edit_dialog(p, root, on_save=lambda: refresh_tags(None))

    def edit_sel():
        s = ftv.selection()
        if s:
            edit_dialog(s[0], root, on_save=lambda: refresh_tags(sel_tag()))

    def untag_sel():
        t = sel_tag()
        s = ftv.selection()
        if not s:
            return
        msg = f"从 {len(s)} 个文件夹上移除标签“{t}”？" if t else f"清除 {len(s)} 个文件夹的全部标签？"
        if not messagebox.askyesno(APP_NAME, msg + "\n（不会删除文件夹本身）"):
            return
        d = _fresh_data()
        for p in s:
            rec = d["folders"].get(norm(p))
            if not rec:
                continue
            new = [x for x in rec["tags"] if x != t] if t else []
            if os.path.isdir(p):
                set_folder_tags(d, p, new, rebuild=False)
            else:
                d["folders"].pop(norm(p), None)
        save_data(d)
        rebuild_view(d)
        refresh_tags(t)

    def open_sel(_=None):
        s = ftv.selection()
        if s and os.path.isdir(s[0]):
            os.startfile(s[0])

    def do_rebuild():
        synced = sync_view_changes()
        if is_installed():
            ensure_watcher()
        missing = rebuild_view(load_data())
        refresh_tags(sel_tag())
        if missing:
            messagebox.showwarning(APP_NAME, "以下文件夹不存在或无法创建链接：\n" + "\n".join(missing[:20]))
        elif synced:
            messagebox.showinfo(APP_NAME, f"已同步 {len(synced)} 项视图变更并重建视图。")
        else:
            messagebox.showinfo(APP_NAME, "标签视图已重建。")

    def toggle_install():
        if is_installed():
            uninstall()
        else:
            install()
        refresh_tags(sel_tag())
        messagebox.showinfo(APP_NAME, "完成。若侧边栏未刷新，请关闭所有资源管理器窗口后重新打开。")

    ftv.bind("<Double-1>", open_sel)
    for txt, fn in [("添加文件夹…", add_folder), ("编辑标签…", edit_sel), ("移除标签", untag_sel),
                    ("在资源管理器打开", open_sel)]:
        ttk.Button(rb, text=txt, command=fn).pack(side="left", padx=(0, 6))
    ttk.Button(rb, text="安装/卸载侧边栏", command=toggle_install).pack(side="right")
    ttk.Button(rb, text="重建视图", command=do_rebuild).pack(side="right", padx=6)

    def _data_mtime():
        try:
            return os.path.getmtime(DATA_FILE)
        except OSError:
            return 0.0

    last_mtime = [_data_mtime()]

    def _poll_external():
        try:
            changed = False if is_watcher_running() else bool(sync_view_changes())
            m = _data_mtime()
            if changed or m != last_mtime[0]:
                last_mtime[0] = m
                refresh_tags(sel_tag())
        except Exception:
            pass
        root.after(2000, _poll_external)

    refresh_tags()
    last_mtime[0] = _data_mtime()
    root.after(2000, _poll_external)
    root.mainloop()


# ----------------------------------------------------------------- CLI
def main(argv):
    if not argv:
        return manager()
    cmd, args = argv[0].lower(), argv[1:]
    d = load_data()
    if cmd == "install":
        install()
    elif cmd == "uninstall":
        uninstall()
    elif cmd == "rebuild":
        synced = sync_view_changes()
        if synced:
            print("已先同步视图变更：")
            for s in synced:
                print(" ", s)
        if is_installed():
            ensure_watcher()
        for m in rebuild_view(load_data()):
            print("跳过：", m)
        print("已重建：", VIEW_ROOT)
    elif cmd == "edit" and args:
        edit_dialog(resolve_view_folder(args[0]))
    elif cmd == "toggle" and len(args) >= 2:
        sync_view_changes()
        if is_installed():
            ensure_watcher()
        d = load_data()
        p = resolve_view_folder(args[0])
        t = args[1]
        tags = folder_tags(d, p)
        if t in tags:
            tags.remove(t)
        else:
            tags.append(t)
        set_folder_tags(d, p, tags)
        print(p, "->", tags)
    elif cmd == "watch":
        watch_view(once="--once" in args)
    elif cmd == "sync":
        changes = sync_view_changes()
        print("\n".join(changes) if changes else "没有需要同步的变化")
    elif cmd in ("add", "remove") and len(args) >= 2:
        sync_view_changes()
        d = load_data()
        p = resolve_view_folder(args[0])
        tags = folder_tags(d, p)
        for t in args[1:]:
            if cmd == "add" and t not in tags:
                tags.append(t)
            elif cmd == "remove" and t in tags:
                tags.remove(t)
        set_folder_tags(d, p, tags)
        print(p, "->", tags)
    elif cmd == "export" and args:
        nt, nf = export_data(os.path.abspath(args[0]))
        print(f"已导出 {nt} 个标签、{nf} 个文件夹 -> {os.path.abspath(args[0])}")
    elif cmd == "import" and args:
        mode = "replace" if "--replace" in args[1:] else "merge"
        ok, missing = import_data(os.path.abspath(args[0]), mode)
        print(f"[{mode}] 已恢复 {ok} 个文件夹")
        for m in missing:
            print("  跳过（不存在）：", m)
    elif cmd == "backup":
        print("已备份：", backup_data("manual"))
    elif cmd == "list":
        for t in d["tags"]:
            fs = folders_with_tag(d, t["name"])
            print(f"[{t['name']}] {t['color']}  ({len(fs)})")
            for f in fs:
                print("    ", f)
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
