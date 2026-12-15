"""Music and volume: what is playing in any app (Spotify, a browser, Media Player and so on),
its controls, and the PC's main volume.

What is playing comes from Windows' own media controls, the same ones the volume pop-up uses.
Windows answers slowly, so that runs on a helper thread and arrives through Player.changed."""
import asyncio
import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from PySide6.QtCore import QObject, Signal

from . import shortcuts

PLAYING = 4                                       # Windows' "playing" status number
SKIP = 10                                         # seconds the skip buttons jump
APP_NAMES = {"chrome": "Chrome", "msedge": "Edge", "firefox": "Firefox", "brave": "Brave", "opera": "Opera",
             "spotify": "Spotify", "spotifyab.spotifymusic": "Spotify", "microsoft.zunemusic": "Media Player",
             "microsoft.zunevideo": "Films & TV", "vlc": "VLC", "applemusic": "Apple Music", "itunes": "iTunes",
             "discord": "Discord", "tidal": "TIDAL", "amazon music": "Amazon Music"}
FALLBACK_KEYS = {"toggle": "playpause", "next": "nexttrack", "previous": "prevtrack"}

_pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="media")


def app_name(aumid):
    """A friendly name for the app that is playing, from its Windows ID."""
    raw = (aumid or "").split("!")[0]
    if raw.lower().endswith(".exe"):
        raw = raw[:-4]
    key = raw.split("_")[0].lower()
    return APP_NAMES.get(key) or APP_NAMES.get(key.split(".")[-1]) or (raw.split("_")[0].split(".")[-1].capitalize() if raw else "")


def clock(seconds):
    seconds = max(0, int(seconds))
    h, rest = divmod(seconds, 3600)
    m, s = divmod(rest, 60)
    return f"{h}:{m:02}:{s:02}" if h else f"{m}:{s:02}"


# -- Windows media controls, on the helper thread -------------------------
async def _session():
    from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager as Manager
    return (await Manager.request_async()).get_current_session()


async def _cover(ref):
    """The album art as PNG or JPEG bytes, or None."""
    if ref is None:
        return None
    from winrt.windows.storage.streams import Buffer, InputStreamOptions
    stream = await ref.open_read_async()
    size = min(int(stream.size), 4 * 1024 * 1024)
    if not size:
        return None
    buf = Buffer(size)
    got = await stream.read_async(buf, size, InputStreamOptions.READ_AHEAD)
    return bytes(got)


async def _read(last_key, last_cover):
    s = await _session()
    if s is None:
        return None
    props = await s.try_get_media_properties_async()
    info = s.get_playback_info()
    line = s.get_timeline_properties()
    controls = info.controls
    playing = info.playback_status == PLAYING
    pos, length = line.position.total_seconds(), line.end_time.total_seconds()
    if playing and line.last_updated_time and length:      # Windows only updates the position now and then
        updated = line.last_updated_time
        if updated.tzinfo is None:
            updated = updated.replace(tzinfo=timezone.utc)
        pos += max(0.0, (datetime.now(timezone.utc) - updated).total_seconds())
    key = (props.title, props.artist, s.source_app_user_model_id)
    try:
        cover = last_cover if key == last_key else await _cover(props.thumbnail)
    except Exception:
        logging.exception("Could not read the album art")
        cover = None
    return {"title": props.title or "", "artist": props.artist or props.album_artist or "", "album": props.album_title or "",
            "app": app_name(s.source_app_user_model_id), "playing": playing,
            "position": min(pos, length) if length else 0.0, "length": length,
            "can_next": controls.is_next_enabled, "can_previous": controls.is_previous_enabled,
            "can_seek": controls.is_playback_position_enabled and length > 0, "key": key, "cover": cover}


async def _do(action, seconds=0):
    """Returns False if nothing is playing, so the caller can press the media key instead."""
    s = await _session()
    if s is None:
        return False
    if action == "toggle":
        await s.try_toggle_play_pause_async()
    elif action == "next":
        await s.try_skip_next_async()
    elif action == "previous":
        await s.try_skip_previous_async()
    elif action == "seek":
        line = s.get_timeline_properties()
        length = line.end_time.total_seconds()
        target = max(0.0, min(length - 1, line.position.total_seconds() + seconds)) if length else 0.0
        await s.try_change_playback_position_async(int(target * 10_000_000))
    return True


def _run(coro_fn, *args):
    return asyncio.run(coro_fn(*args))


class Player(QObject):
    """Ask with poll(); the answer arrives in `changed` as a dict, or None when nothing is playing."""
    changed = Signal(object)

    def __init__(self):
        super().__init__()
        self.state, self.busy = None, False

    def poll(self):
        if self.busy:
            return
        self.busy = True
        last = self.state or {}
        _pool.submit(_run, _read, last.get("key"), last.get("cover")).add_done_callback(self._got)

    def _got(self, fut):                              # on the helper thread; the signal hops to the main one
        self.busy = False
        try:
            self.state = fut.result()
        except Exception:
            logging.exception("Could not read what is playing")
            self.state = None
        self.changed.emit(self.state)

    def do(self, action, seconds=0):
        def done(fut):
            try:
                handled = fut.result()
            except Exception:
                logging.exception("Media control %s failed", action)
                handled = False
            if not handled and action in FALLBACK_KEYS:
                shortcuts.send([FALLBACK_KEYS[action]])   # nothing reported itself: the media key still works
            self.poll()
        _pool.submit(_run, _do, action, seconds).add_done_callback(done)


_player = []


def player():
    if not _player:
        _player.append(Player())
    return _player[0]


# -- volume ---------------------------------------------------------------
def _endpoint():
    from pycaw.pycaw import AudioUtilities
    return AudioUtilities.GetSpeakers().EndpointVolume


def volume():
    """(percent, muted) for the main speakers, or (None, False) if Windows will not say."""
    try:
        ev = _endpoint()
        return round(ev.GetMasterVolumeLevelScalar() * 100), bool(ev.GetMute())
    except Exception:
        logging.exception("Could not read the volume")
        return None, False


def set_volume(percent):
    try:
        ev = _endpoint()
        ev.SetMasterVolumeLevelScalar(max(0, min(100, int(percent))) / 100, None)
        if percent > 0 and ev.GetMute():
            ev.SetMute(0, None)
    except Exception:
        logging.exception("Could not set the volume")


def set_mute(muted):
    try:
        _endpoint().SetMute(1 if muted else 0, None)
    except Exception:
        logging.exception("Could not mute")
