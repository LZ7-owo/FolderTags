<p align="center">
  <a href="./README.md">简体中文</a> | <b>English</b>
</p>

# 🏷️ FolderTags — Folder Tags for Windows File Explorer

> A folder can only live in one place, but it can belong to many categories.

Project folders scattered across drive D, drive E, the desktop and cloud drives? Finding "every project related to video" comes down to memory?
**FolderTags** brings the **tags** feature that macOS Finder has had for years to Windows File Explorer: put colored tags such as `Code`, `Project` or `Video` on any folder, then click a tag in the navigation pane to see every folder that carries it. **No files are moved or copied.**

> **Note:** The tool's interface is currently in Chinese. Wherever this guide mentions a button or menu, the original Chinese label is shown with an English translation, so you can match it on screen.

---

## ✨ Highlights

- **Tags in the navigation pane**: A new 「标签」 (Tags) node appears in File Explorer's left pane, with your colored tags underneath. Open one to see all matching folders.
- **Native "Tags" column**: Tags are written to a standard Windows property, so you can add the "Tags" column in Details view and see each folder's tags directly.
- **One-click tagging from the context menu**: Right-click a folder → 「添加/移除标签」 (Add/Remove Tag) → pick a tag. Click it again to remove it.
- **Delete the link = remove the tag**: Delete a folder inside a tag view and it is simply removed from that tag. **The real folder is never touched.**
- **Multiple tags per folder**: The same folder can belong to both `Code` and `Project` and shows up under each.
- **Graphical manager**: Create, rename, recolor and delete tags, and manage folders in bulk.
- **Safe data**: Tag data is stored separately from the program, backed up automatically before every change (last 30 copies kept), and can be exported and imported.
- **Lightweight**: Background sync is driven purely by file system events. When idle it uses zero CPU and zero disk I/O, with about 15 MB of memory.
- **Portable and non-invasive**: No code is injected into File Explorer, no administrator rights are needed, everything stays within the current user, and one click uninstalls it completely.

---

## 📦 Installation

### Step 1: Prepare the files

Put these two files in **the same folder**, somewhere you **won't move or delete later**, for example `D:\Tools\FolderTags\`:

```
FolderTags\
├─ foldertags.py      the program
└─ 标签管理器.bat     double-click to launch ("Tag Manager")
```

> ⚠️ After installation, the context menu and auto-start entries remember this location. If you need to move the folder later, uninstall first, move it, then install again.

### Step 2: Install Python (skip if already installed)

1. Download **Python 3.12 or later** from <https://www.python.org/downloads/>.
2. Run the installer, **make sure to tick `Add python.exe to PATH` at the bottom**, then click `Install Now`.
3. Leave everything else at the defaults. The tkinter GUI library is installed together with Python.

> Not sure whether Python is installed? Press `Win + R`, type `cmd` and press Enter, then type `py --version`. If it shows `Python 3.12.x` or later, you can skip this step.

### Step 3: Double-click 「标签管理器.bat」

- On first run it automatically installs the **Pillow** library (used to draw the colored tag icons). This needs an internet connection and takes about ten seconds.
- When it's done, the Folder Tag Manager window opens.

> If the automatic install fails, open cmd and run `py -m pip install pillow`, then double-click the file again.

### Step 4: Install into File Explorer

1. In the lower-right corner of the manager window, click **「安装/卸载侧边栏」** (Install/Uninstall Sidebar).
2. When the "done" message appears, **close every File Explorer window and open a new one**.
3. A **「标签」** (Tags) node appears in the left navigation pane, with four sample tags: `Code / Project / Source / Video`.

You're all set 🎉

---

## 🚀 Usage

### Tag a folder

| Method | Steps |
| --- | --- |
| **Context menu (fastest)** | Right-click a folder → **Show more options** (or press `Shift + F10`) → **「添加/移除标签」** (Add/Remove Tag) → click a tag name |
| **Edit dialog** | Right-click → Show more options → **「编辑文件夹标签」** (Edit Folder Tags), tick several tags, or create a new tag right there |
| **Manager** | Select a tag on the left → click 「添加文件夹…」 (Add Folder…) → choose a folder |

### Find folders by tag

Click **「标签」 → 「Code」** in File Explorer's left pane. Every folder tagged `Code` is listed; double-click to open it.

### Remove a tag

| Method | Steps |
| --- | --- |
| **Delete it in the tag view** | In 「标签」 → `Code`, select a folder and press `Delete` (or right-click → Delete). It no longer has the `Code` tag |
| **Context menu** | On a folder that already has the tag, click 「添加/移除标签」 → `Code` again to remove it |
| **Manager** | Select the folder → click 「移除标签」 (Remove Tag) |

> 💡 Folders inside a tag view are only **links** (NTFS directory junctions). Deleting a link **only removes the tag and never deletes any file in the real folder**.

### Show the "Tags" column in File Explorer

In Details view of any folder, right-click a column header → tick **Tags**. If it isn't listed, click "More…" to find it.

### Manage tags

On the left side of the manager you can **create, rename, recolor and delete** tags. Deleting a tag only removes it from folders; the folders themselves are not deleted.

---

## 🛠️ Customization

Open `foldertags.py` in Notepad or any code editor and change these settings near the top of the file:

```python
APP_NAME = "标签"                # name of the navigation pane node
UI_FONT = "Microsoft YaHei UI"   # manager font
UI_FONT_SIZE = 11                # manager font size; increase it if text looks too small
```

Save the file, click 「安装/卸载侧边栏」 twice in the manager (uninstall, then install again), and restart File Explorer for the changes to take effect.

---

## 💾 Data and Backups

| What | Where |
| --- | --- |
| Tag ↔ folder mapping | `%APPDATA%\FolderTags\data.json` |
| Automatic backups (last 30 kept) | `%APPDATA%\FolderTags\backups\` |
| Tag views shown in the navigation pane | `%USERPROFILE%\FolderTags\` |
| Each folder's own copy of its tags | the hidden `desktop.ini` file inside the folder |

Updating `foldertags.py` does not affect your existing tag data. You can also export and import from the command line:

```bat
py foldertags.py export my-tags.json
py foldertags.py import my-tags.json
```

<details>
<summary>All command-line options</summary>

```text
py foldertags.py                     open the tag manager
py foldertags.py install             install navigation node + context menu + background sync
py foldertags.py uninstall           uninstall (tag data is kept)
py foldertags.py add <folder> <tag...>
py foldertags.py remove <folder> <tag...>
py foldertags.py toggle <folder> <tag>
py foldertags.py list                list all tags and folders
py foldertags.py rebuild             rebuild the tag views
py foldertags.py sync                manually sync additions/deletions made in the views
py foldertags.py export <file.json>
py foldertags.py import <file.json> [--replace]
py foldertags.py backup              back up now
```

</details>

---

## 🧹 Uninstall

1. Double-click 「标签管理器.bat」 → click **「安装/卸载侧边栏」** (Install/Uninstall Sidebar). The navigation node, context menu, auto-start entry and background sync process are all removed.
2. To remove everything, also delete the folders `%APPDATA%\FolderTags` (tag data) and `%USERPROFILE%\FolderTags` (tag views).

> Make sure you have completed step 1 before deleting `%USERPROFILE%\FolderTags`. It only contains links, so deleting it does not affect your real folders.

---

## ❓ FAQ

**Q: The 「标签」 (Tags) node doesn't appear after installing.**
Close **all** File Explorer windows and open a new one. If it still doesn't show, restart "Windows Explorer" from Task Manager.

**Q: I can't find 「添加/移除标签」 (Add/Remove Tag) in the context menu.**
The new Windows 11 context menu doesn't show it. Click "Show more options", or select the folder and press `Shift + F10`.

**Q: The "Tags" column is empty.**
The tool sets the "read-only" attribute on tagged folders so that File Explorer reads `desktop.ini`. This attribute has no real effect on the folder; files inside can still be read and written normally.

**Q: What if I move or rename the original folder?**
Its tag links will break. In the manager, broken folders are marked 「[不存在]」 (missing); remove them and tag the folder again.

**Q: Will antivirus software block it?**
The tool only writes to the current user's registry (`HKCU`) and to `desktop.ini` files inside folders, and needs no administrator rights. If it gets flagged by mistake, add its folder to your trusted list.

---

## 🔍 How It Works (for the curious)

- **Tag storage**: Tags are written to the `System.Keywords` property in each folder's `desktop.ini`, which File Explorer's native "Tags" column reads directly.
- **Tag views**: NTFS directory junctions pointing to the real folders are created under `%USERPROFILE%\FolderTags\<tag name>\`.
- **Navigation pane node**: A delegate-folder shell namespace extension is registered under `HKCU`, pointing to the view directory above.
- **Two-way sync**: A background process watches the view directory with `FindFirstChangeNotificationW`. When a link is deleted or added, the tag data is updated accordingly.

## Requirements

- Windows 10 / Windows 11
- Python 3.12+ (with tkinter)
- Pillow
- NTFS file system (FAT32 / exFAT partitions, such as on USB drives, don't support directory junctions)
