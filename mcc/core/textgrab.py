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


async def read_text(png):
    """The words in a PNG picture, one line of text per line."""
    from winrt.windows.graphics.imaging import BitmapDecoder
    from winrt.windows.media.ocr import OcrEngine
    from winrt.windows.storage.streams import DataWriter, InMemoryRandomAccessStream
    engine = OcrEngine.try_create_from_user_profile_languages()
    if engine is None:
        raise NoLanguage()
    stream = InMemoryRandomAccessStream()
    writer = DataWriter(stream)
    writer.write_bytes(png)                       # bytes work as a buffer
    await writer.store_async()
    writer.detach_stream()
    stream.seek(0)
    decoder = await BitmapDecoder.create_async(stream)
    bitmap = await decoder.get_software_bitmap_async()
    result = await engine.recognize_async(bitmap)
    return "\n".join(line.text for line in result.lines).strip()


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
