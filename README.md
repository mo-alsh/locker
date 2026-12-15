# Locker

A dark desktop app for Windows with a notch at the top of your screen, like a phone's Dynamic Island.
Hover over it to see your timers, notes, checklists, apps, shortcuts and live PC stats, without opening anything.

## Download

**[Get the latest Locker-Setup.exe](../../releases/latest)**, double-click it, and Locker opens.
No admin password needed. Windows 10 or 11, 64-bit.

Locker is not code-signed, so the first time Windows may say "Windows protected your PC".
Click **More info**, then **Run anyway**.

## What it does

- **The notch:** sits at the top of your screen. Hover to open it, scroll to move between pages.
  Attach it to the top edge or let it float. Pick its size, see-through level and colours.
- **When it is closed:** the small pill shows your timer, or cycles through CPU, GPU and memory use,
  network speed, and the time and date.
- **Pages in the notch:** your favourite apps, keyboard shortcuts (snip, undo, lock, volume...), a checklist,
  notes in tabs like a browser, study widgets, and PC widgets for CPU, GPU, memory, Wi-Fi speed,
  disk space and battery.
- **Study Hub:** a study timer and log, Pomodoro, a chapter tracker for your book, and countdowns to your exams.
- **Lists & Notes:** checklists and notes, also editable straight from the notch.
- **PC Cleaner:** sorts your Downloads folder and finds big and duplicate files. It always asks before it changes anything.
- **Home:** your streak, badges, a quote of the day and two quick break games.

The first time it opens, Locker asks for your name, subjects and an exam date. Everything is optional.

## Your data

Everything stays on your PC in `%USERPROFILE%\.locker\data`. No accounts, no cloud.
To back up, copy that folder. **Settings → Factory reset** starts Locker fresh; it moves your data into
a backup folder first instead of deleting it.

## Run from the source code

Needs [uv](https://docs.astral.sh/uv/) (`winget install astral-sh.uv`).

```powershell
.\setup.bat
```

This makes a Python environment in `%USERPROFILE%\.locker` and adds Locker to the Start menu and desktop.

Run the tests:

```powershell
python -m pytest
```

## Build the installer

```powershell
powershell -ExecutionPolicy Bypass -File packaging\build.ps1
```

This makes `dist\Locker\Locker.exe` and `dist\Locker-portable.zip`, plus `dist\Locker-Setup.exe` if
[Inno Setup](https://jrsoftware.org/isinfo.php) is installed. Pushing a tag like `v1.0.0` to GitHub builds
both on GitHub and publishes them as a release.

## Made with

Python 3.12, PySide6 (Qt) and SQLite. MIT licence.
