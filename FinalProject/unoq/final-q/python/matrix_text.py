"""
5x7 bitmap font + text rendering for the UNO Q's 8x13 LED matrix.

Lifted from ArduinoDisplay/python/main.py so the final-project app can scroll
text without the weather-app baggage. Frames are numpy uint8 arrays shaped
(8, 13), brightness 0-7, ready for Bridge.call("draw", ...).
"""

import unicodedata

import numpy as np

MATRIX_ROWS = 8
MATRIX_COLS = 13
GLYPH_WIDTH = 5
GLYPH_HEIGHT = 7
BRIGHTNESS = 7

# 5x7 bitmap font (rows top->bottom). A-Z, 0-9, space, "!", "-", "°".
FONT = {
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "C": ["01111", "10000", "10000", "10000", "10000", "10000", "01111"],
    "D": ["11110", "10001", "10001", "10001", "10001", "10001", "11110"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "G": ["01111", "10000", "10000", "10011", "10001", "10001", "01111"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["11111", "00100", "00100", "00100", "00100", "00100", "11111"],
    "J": ["00111", "00010", "00010", "00010", "00010", "10010", "01100"],
    "K": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    "N": ["10001", "11001", "10101", "10101", "10011", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "Q": ["01110", "10001", "10001", "10001", "10101", "10010", "01101"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "V": ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
    "W": ["10001", "10001", "10001", "10101", "10101", "10101", "01010"],
    "X": ["10001", "10001", "01010", "00100", "01010", "10001", "10001"],
    "Y": ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
    "Z": ["11111", "00001", "00010", "00100", "01000", "10000", "11111"],
    "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00010", "00100", "01000", "11111"],
    "3": ["11111", "00010", "00100", "00010", "00001", "10001", "01110"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    "6": ["00110", "01000", "10000", "11110", "10001", "10001", "01110"],
    "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    "9": ["01110", "10001", "10001", "01111", "00001", "00010", "01100"],
    " ": ["00000", "00000", "00000", "00000", "00000", "00000", "00000"],
    "!": ["00100", "00100", "00100", "00100", "00100", "00000", "00100"],
    "-": ["00000", "00000", "00000", "11111", "00000", "00000", "00000"],
    "?": ["01110", "10001", "00001", "00010", "00100", "00000", "00100"],
    ".": ["00000", "00000", "00000", "00000", "00000", "00000", "00100"],
    "°": ["01100", "10010", "10010", "01100", "00000", "00000", "00000"],
}


def sanitize_text(text: str) -> str:
    """Strip accents/unsupported characters so every char has a glyph."""
    normalized = unicodedata.normalize("NFKD", str(text))
    ascii_only = normalized.encode("ascii", "ignore").decode("ascii")
    return "".join(ch if ch.upper() in FONT else " " for ch in ascii_only.upper())


def text_to_columns(text: str):
    """Turn a string into a list of 7-bit columns (one strip per pixel-column)."""
    columns = []
    for ch in sanitize_text(text):
        glyph = FONT.get(ch, FONT[" "])
        for col in range(GLYPH_WIDTH):
            columns.append([1 if glyph[row][col] == "1" else 0 for row in range(GLYPH_HEIGHT)])
        columns.append([0] * GLYPH_HEIGHT)  # 1px spacing between characters
    return columns


def render_window(columns, offset: int) -> np.ndarray:
    """Render one 8x13 frame of the column strip starting at `offset`."""
    arr = np.zeros((MATRIX_ROWS, MATRIX_COLS), dtype=np.uint8)
    for x in range(MATRIX_COLS):
        idx = offset + x
        if 0 <= idx < len(columns):
            col = columns[idx]
            for y in range(GLYPH_HEIGHT):
                if col[y]:
                    arr[y, x] = BRIGHTNESS
    return arr


def scroll_frames(text: str):
    """Yield the frames that scroll `text` right-to-left across the matrix."""
    columns = text_to_columns(text)
    # start off the right edge, end once the last column has left the left edge
    for offset in range(-MATRIX_COLS, len(columns) + 1):
        yield render_window(columns, offset)


def blank_frame() -> np.ndarray:
    return np.zeros((MATRIX_ROWS, MATRIX_COLS), dtype=np.uint8)
