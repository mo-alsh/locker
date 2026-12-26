"""Text extractor: snip part of the screen and copy the words in it.

It uses the Windows snip (Win + Shift + S) and Windows' own text recognition, so nothing is sent anywhere.
Reading the text takes a moment, so that runs on the media helper thread."""
import asyncio
import logging

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QObject, Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication

WAIT_MS = 2 * 60 * 1000          # stop waiting if no snip is taken within 2 minutes
SMALL = 1000                     # snips smaller than this are enlarged, which helps with small writing
BIGGEST = 2600                   # the largest picture Windows text recognition reads (OcrEngine.MaxImageDimension)


class NoLanguage(Exception):
    """Windows has no text recognition language installed."""


def png_bytes(image):
    """The picture as PNG, enlarged when small and kept under the size Windows can read."""
    if image.width() < SMALL and image.height() < SMALL:
        image = image.scaled(image.width() * 2, image.height() * 2, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    if max(image.width(), image.height()) > BIGGEST:
        image = image.scaled(BIGGEST, BIGGEST, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    data = QByteArray()
    buf = QBuffer(data)
    buf.open(QIODevice.WriteOnly)
    image.save(buf, "PNG")
    return bytes(data)


def _arabic(word):
    """How many Arabic letters a word has."""
    return sum(c.isalpha() and ("\u0600" <= c <= "\u06ff" or "\u0750" <= c <= "\u077f" or "\ufb50" <= c <= "\ufefc")
               for c in word)


def _latin(word):
    return any(c.isalpha() for c in word) and not _arabic(word)


def _flip_runs(words, wanted):
    """Turns round each run of neighbouring words that `wanted` says yes to."""
    out, run = [], []
    for w in words:
        if wanted(w):
            run.append(w)
        else:
            out += run[::-1] + [w]
            run = []
    return out + run[::-1]


def reading_order(words):
    """Words as they stand on the screen from left to right, put in the order you read them.
    Arabic is read from the right, but English words inside it still go left to right."""
    arabic = sum(1 for w in words if _arabic(w))
    if not arabic:
        return list(words)
    if arabic >= sum(1 for w in words if _latin(w)):
        return _flip_runs(words[::-1], _latin)
    return _flip_runs(words, _arabic)                 # an English line with some Arabic in it


def _same_place(a, b):
    """True when two lines, as (left, top, right, bottom, words), cover the same bit of the picture."""
    return a[0] < b[2] and b[0] < a[2] and b[1] < (a[1] + a[3]) / 2 < b[3]


def merge(main, arabic):
    """The final text from two readings of one picture, each a list of (left, top, right, bottom, words).
    The Arabic reader is only trusted for lines with Arabic in them: it muddles punctuation in English."""
    if not any(_arabic(w) >= 2 for line in arabic for w in line[4]):
        return "\n".join(" ".join(line[4]) for line in main).strip()
    out, used = [], set()                             # out: (top, text)
    for line in arabic:
        same = [i for i, m in enumerate(main) if _same_place(line, m) or _same_place(m, line)]
        if any(_arabic(w) for w in line[4]) or not same:
            out.append((line[1], " ".join(reading_order(line[4]))))
        else:
            out += [(main[i][1], " ".join(main[i][4])) for i in same if i not in used]
        used.update(same)
    for i, m in enumerate(main):                      # lines only the usual reader noticed
        if i not in used:
            at = next((n for n, (top, _) in enumerate(out) if top > m[1]), len(out))
            out.insert(at, (m[1], " ".join(m[4])))
    return "\n".join(text for _, text in out).strip()


def _engines():
    """(the reader for your usual language, the Arabic reader or None)."""
    from winrt.windows.media.ocr import OcrEngine
    langs = list(OcrEngine.available_recognizer_languages)
    ar = next((x for x in langs if x.language_tag.lower().startswith("ar")), None)
    main = OcrEngine.try_create_from_user_profile_languages()
    if main is None or main.recognizer_language.language_tag.lower().startswith("ar"):
        other = next((x for x in langs if not x.language_tag.lower().startswith("ar")), None)
        main = OcrEngine.try_create_from_language(other) if other else main
    arabic = OcrEngine.try_create_from_language(ar) if ar else None
    if main is None and arabic is None:
        raise NoLanguage()
    return main or arabic, arabic


def _lines(result):
    out = []
    for line in result.lines:
        words = sorted(((w.bounding_rect, w.text) for w in line.words), key=lambda x: x[0].x)
        if words:
            out.append((min(r.x for r, _ in words), min(r.y for r, _ in words), max(r.x + r.width for r, _ in words),
                        max(r.y + r.height for r, _ in words), [s for _, s in words]))
    return out


async def read_text(png):
    """The words in a PNG picture, one line of text per line. Reads Arabic too when Windows has it installed."""
    import winrt.windows.foundation.collections  # noqa: F401  (needed to list the languages)
    from winrt.windows.graphics.imaging import BitmapDecoder
    from winrt.windows.storage.streams import DataWriter, InMemoryRandomAccessStream
    engine, arabic = _engines()
    stream = InMemoryRandomAccessStream()
    writer = DataWriter(stream)
    writer.write_bytes(png)                       # bytes work as a buffer
    await writer.store_async()
    writer.detach_stream()
    stream.seek(0)
    decoder = await BitmapDecoder.create_async(stream)
    bitmap = await decoder.get_software_bitmap_async()
    main = _lines(await engine.recognize_async(bitmap))
    return merge(main, _lines(await arabic.recognize_async(bitmap)) if arabic else [])


class Grabber(QObject):
    """Waits for the next snip on the clipboard, reads the text in it and copies that text."""
    copied = Signal(str)          # the text that was copied
    nothing = Signal()            # the snip had no text in it
    failed = Signal(str)          # a short reason

    _got = Signal(object)         # from the helper thread: text, or an exception

    def __init__(self):
        super().__init__()
        self.waiting = False
        self.give_up = QTimer(self)
        self.give_up.setSingleShot(True)
        self.give_up.setInterval(WAIT_MS)
        self.give_up.timeout.connect(self.stop)
        self._got.connect(self._finish)
        QGuiApplication.clipboard().dataChanged.connect(self.changed)

    def start(self):
        self.waiting = True
        self.give_up.start()

    def stop(self):
        self.waiting = False
        self.give_up.stop()

    def changed(self):
        if not self.waiting:
            return
        clip = QGuiApplication.clipboard()
        if not clip.mimeData().hasImage():
            return
        image = clip.image()
        if image.isNull():
            return
        self.stop()
        try:
            png = png_bytes(image)
        except Exception as e:
            logging.exception("Could not get the snip ready for reading")
            self.failed.emit(str(e))
            return
        from .media import _pool
        _pool.submit(lambda: asyncio.run(read_text(png))).add_done_callback(self._done)

    def _done(self, fut):                             # on the helper thread
        try:
            self._got.emit(fut.result())
        except Exception as e:
            self._got.emit(e)

    def _finish(self, result):
        if isinstance(result, NoLanguage):
            self.failed.emit("Windows has no text recognition language. Add one in Windows Settings › "
                             "Time & language › Language.")
        elif isinstance(result, Exception):
            logging.error("Text extractor failed: %r", result)
            self.failed.emit("Windows could not read that snip.")
        elif not result:
            self.nothing.emit()
        else:
            QGuiApplication.clipboard().setText(result)
            self.copied.emit(result)


_grabber = []


def grabber():
    if not _grabber:
        _grabber.append(Grabber())
    return _grabber[0]
