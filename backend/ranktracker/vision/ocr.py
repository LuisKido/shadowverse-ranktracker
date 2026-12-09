"""Read text lines from an image with the OCR built into Windows.

Windows.Media.Ocr needs the Spanish OCR language installed (it comes with the
Spanish language pack; check with Get-WindowsCapability -Online -Name 'Language.OCR*')."""

import asyncio
from dataclasses import dataclass

import cv2
import numpy as np

LANGUAGE = "es-MX"


@dataclass(frozen=True)
class OcrLine:
    """A line of text and its bounding box, in pixels of the image that was read."""

    text: str
    x: int
    y: int
    width: int
    height: int


class OcrUnavailable(Exception):
    """Windows OCR, or its Spanish language, is not available on this machine."""


class WindowsOcr:
    def __init__(self, language: str = LANGUAGE) -> None:
        try:
            from winrt.windows.globalization import Language
            from winrt.windows.graphics.imaging import BitmapAlphaMode, BitmapPixelFormat, SoftwareBitmap
            from winrt.windows.media.ocr import OcrEngine
            from winrt.windows.storage.streams import DataWriter
        except ImportError as error:
            raise OcrUnavailable(f"Windows OCR bindings are not installed: {error}") from error
        engine = OcrEngine.try_create_from_language(Language(language))
        if engine is None:
            raise OcrUnavailable(f"Windows OCR has no recognizer for {language}")
        self._engine = engine
        self._bitmap = (SoftwareBitmap, BitmapPixelFormat.BGRA8, BitmapAlphaMode.PREMULTIPLIED, DataWriter)
        self._loop = asyncio.new_event_loop()

    def read_lines(self, image_bgr: np.ndarray) -> list[OcrLine]:
        software_bitmap, pixel_format, alpha_mode, data_writer = self._bitmap
        bgra = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2BGRA)
        height, width = bgra.shape[:2]
        writer = data_writer()
        writer.write_bytes(bgra.tobytes())
        bitmap = software_bitmap.create_copy_from_buffer(writer.detach_buffer(), pixel_format, width, height, alpha_mode)
        result = self._loop.run_until_complete(self._engine.recognize_async(bitmap))
        return [_line(line) for line in result.lines if line.words]


def _line(line) -> OcrLine:
    boxes = [word.bounding_rect for word in line.words]
    left, top = min(box.x for box in boxes), min(box.y for box in boxes)
    right = max(box.x + box.width for box in boxes)
    bottom = max(box.y + box.height for box in boxes)
    return OcrLine(text=line.text, x=round(left), y=round(top), width=round(right - left), height=round(bottom - top))
