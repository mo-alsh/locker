<div align="center">

# 🔒 Locker

**A notch for your Windows PC, like a phone's Dynamic Island.**
Hover over the top of your screen to see your timers, notes, checklists, apps, shortcuts and live PC stats,
without opening anything.

[**⬇ Download for Windows**](https://github.com/mo-alsh/locker/releases/latest) &nbsp;·&nbsp; [How to use it](docs/GUIDE.md) &nbsp;·&nbsp; Free and open source

![The Locker notch open on the Main page](docs/screenshots/notch-main.png)

</div>

## Download and install

1. Go to the **[latest release](https://github.com/mo-alsh/locker/releases/latest)**.
2. Under **Assets**, click **Locker-Setup.exe** to download it.
3. Open the downloaded file.
4. If Windows says **"Windows protected your PC"**, click **More info**, then **Run anyway**.
   This shows because Locker is not code-signed (signing costs money), not because anything is wrong.
5. Pick your options (desktop shortcut, start with Windows) and click **Install**. No admin password is needed.
6. Locker opens and asks for your name and courses. You can skip this.
7. Move your mouse to the **top middle of your screen**. The notch opens.

Prefer not to install? Download **Locker-portable.zip** instead, unzip it anywhere and run `Locker.exe`.

Works on Windows 10 and 11 (64-bit).

**New to Locker?** The **[full guide](docs/GUIDE.md)** walks through everything step by step.

## What it does

### The notch

A small pill sits at the top of your screen. Hover over it and it opens into the notch. Scroll to move
between its pages: **Main, Apps, Shortcuts, Lists, Snips, Performance and Music**. It can be attached to
the top edge or float like an island. If the pill covers something, like a browser tab, drag the handle on its
right (the dots) to slide it left or right. Resting on the handle never opens the notch.

| Attached to the top | Floating |
|---|---|
| ![The pill attached to the top](docs/screenshots/pill-attached.png) | ![The pill floating](docs/screenshots/pill-floating.png) |

When no timer is running, the pill takes turns showing the time, CPU, GPU and memory use, and network speed.

### Checklists and notes, straight from the notch

Type a task and press Enter. Click it to tick it off. Scroll down, or click the second dot on the right,
for your notes, which open in tabs like a web browser. No window opens: you type right in the notch.

| Checklist | Notes in tabs |
|---|---|
| ![The checklist in the notch](docs/screenshots/notch-checklist.png) | ![Notes in tabs in the notch](docs/screenshots/notch-notes.png) |

### Music controls

See what is playing in any app (Spotify, YouTube in a browser, Media Player and more), with the album art.
Play, pause, skip to the next or previous song, jump back or ahead 10 seconds, drag to any point, and
change or mute your PC's volume.

![The Music page](docs/screenshots/notch-music.png)

### Performance

CPU, GPU and memory use, Wi-Fi or network speed, free disk space, and battery or power, all on one page.

![CPU, GPU, memory, network, disk and power widgets](docs/screenshots/notch-performance.png)

### Deadlines

Add an exam or due date and the Main page counts down to it in days and hours, turning orange, then red,
as it gets close (see the picture at the top). Nothing is set up for you: click **Add deadline** to add your own.

### Shortcuts, snips and apps

One click to open Task Manager, show the desktop, lock your PC, record your screen, reopen a closed tab, snap a window left or right and more. **Text extractor** works like the Snipping Tool, but copies the words in what you snip, so you can paste text out of a picture, a video or a PDF. The **Snips** page
has Snip & save, your Snips folder, and your clipboard history.
Hover over one for a moment to see its name. Add your favourite apps to the **Apps** page and make your
own shortcuts for any key combination, app, file or website.

| Shortcuts | Snips |
|---|---|
| ![The Shortcuts page](docs/screenshots/notch-shortcuts.png) | ![The Snips page](docs/screenshots/notch-snips.png) |

### The Locker window

Open it from the Start menu, the tray icon near the clock, or press **Ctrl+Alt+M**.

| Home | Study Hub |
|---|---|
| ![Home: streak, study time and badges](docs/screenshots/app-home.png) | ![Study Hub: study timer and history](docs/screenshots/app-study.png) |
| **Lists & Notes** | **PC Cleaner** |
| ![Lists and Notes page](docs/screenshots/app-lists-notes.png) | ![PC Cleaner page](docs/screenshots/app-cleaner.png) |
| **Notch & Shortcuts** | **Settings** |
| ![The notch layout editor](docs/screenshots/app-notch-settings.png) | ![Settings: name, startup and colours](docs/screenshots/app-settings.png) |

- **Home:** your study streak, time studied this week, badges, a quote of the day and twelve quick break games for your reactions, focus and memory, three of them endless runs where you chase your own record.
- **Study Hub:** a study timer with a full history, Pomodoro and countdowns to exams.
- **Lists & Notes:** every checklist and note, with more room than the notch.
- **PC Cleaner:** sorts your Downloads folder into folders (with undo) and finds large and duplicate files.
  It never deletes anything without asking, and even then files go to the Recycle Bin.
- **Notch & Shortcuts:** arrange the notch's pages, make your own shortcuts, and run several timers.
- **Settings:** your name and courses, start with Windows, theme colours, hotkey and factory reset.

## Your data stays on your PC

No account, no cloud, no tracking. Everything is saved in `%USERPROFILE%\.locker\data`.
To back up, copy that folder. **Settings → Factory reset** starts Locker fresh, and moves your old data
into a backup folder instead of deleting it.

## For developers

<details>
<summary>Run from source, run the tests, build the installer</summary>

Needs [uv](https://docs.astral.sh/uv/) (`winget install astral-sh.uv`).

```powershell
.\setup.bat                     # makes a Python environment in %USERPROFILE%\.locker and adds shortcuts
python -m pytest                # the tests
powershell -ExecutionPolicy Bypass -File packaging\build.ps1   # builds dist\Locker\Locker.exe and a portable zip
```

`build.ps1` also makes `dist\Locker-Setup.exe` if [Inno Setup](https://jrsoftware.org/isinfo.php) is installed.
Pushing a tag such as `v1.0.1` makes GitHub build both and publish a release.

Made with Python 3.12, PySide6 (Qt) and SQLite.

</details>

## Licence

MIT. Free to use, change and share.
