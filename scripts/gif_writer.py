# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""A small animated GIF writer for the documentation GIFs. Needs numpy (Blender's
bundled Python has it), nothing else.

All frames share one 256 colour palette, picked from the colours that occur most
often. Each frame after the first stores only the rectangle that changed.
"""

import struct

import numpy as np

_BITS = 5  # bits per channel when counting colours for the palette
_LEVELS = 1 << _BITS


def _keys(rgb: np.ndarray) -> np.ndarray:
    q = (rgb >> (8 - _BITS)).astype(np.int32)
    return (q[..., 0] << (2 * _BITS)) | (q[..., 1] << _BITS) | q[..., 2]


def _palette(frames: list[np.ndarray], keep: list[tuple[int, int, int]]) -> np.ndarray:
    counts = np.zeros(_LEVELS**3, dtype=np.int64)
    for frame in frames:
        counts += np.bincount(_keys(frame).ravel(), minlength=_LEVELS**3)
    popular = np.argsort(counts)[::-1]
    popular = popular[counts[popular] > 0][: 256 - len(keep)]
    shift = 8 - _BITS
    centre = 1 << (shift - 1)
    colours = np.stack(
        [
            ((popular >> (2 * _BITS)) & (_LEVELS - 1)) << shift,
            ((popular >> _BITS) & (_LEVELS - 1)) << shift,
            (popular & (_LEVELS - 1)) << shift,
        ],
        axis=1,
    ) + centre
    palette = np.array(list(keep) + colours.tolist(), dtype=np.int32)
    return np.vstack([palette, np.zeros((256 - len(palette), 3), dtype=np.int32)])


def _lookup(palette: np.ndarray) -> np.ndarray:
    """Nearest palette index for every reduced colour key."""
    shift = 8 - _BITS
    keys = np.arange(_LEVELS**3)
    rgb = np.stack(
        [
            (keys >> (2 * _BITS)) & (_LEVELS - 1),
            (keys >> _BITS) & (_LEVELS - 1),
            keys & (_LEVELS - 1),
        ],
        axis=1,
    )
    rgb = (rgb << shift) + (1 << (shift - 1))
    table = np.empty(len(keys), dtype=np.uint8)
    for start in range(0, len(keys), 4096):
        chunk = rgb[start : start + 4096, None, :] - palette[None, :, :]
        table[start : start + 4096] = np.argmin((chunk * chunk).sum(axis=2), axis=1)
    return table


def _lzw(indices: bytes) -> bytes:
    """GIF LZW with 8 bit minimum code size, packed into sub-blocks."""
    clear, end = 256, 257
    out = bytearray()
    bit_buffer = bit_count = 0

    def emit(code: int, size: int) -> None:
        nonlocal bit_buffer, bit_count
        bit_buffer |= code << bit_count
        bit_count += size
        while bit_count >= 8:
            out.append(bit_buffer & 0xFF)
            bit_buffer >>= 8
            bit_count -= 8

    table: dict[int, int] = {}
    next_code, size = 258, 9
    emit(clear, size)
    prefix = indices[0]
    for byte in indices[1:]:
        key = (prefix << 8) | byte
        code = table.get(key)
        if code is not None:
            prefix = code
            continue
        emit(prefix, size)
        if next_code < 4096:
            table[key] = next_code
            next_code += 1
            if next_code > (1 << size) and size < 12:
                size += 1
        else:
            emit(clear, size)
            table.clear()
            next_code, size = 258, 9
        prefix = byte
    emit(prefix, size)
    emit(end, size)
    if bit_count:
        out.append(bit_buffer & 0xFF)

    blocks = bytearray([8])
    for start in range(0, len(out), 255):
        chunk = out[start : start + 255]
        blocks.append(len(chunk))
        blocks += chunk
    blocks.append(0)
    return bytes(blocks)


def write_gif(
    path: str,
    frames: list[np.ndarray],
    delays_ms: list[int],
    keep_colours: list[tuple[int, int, int]] = (),
) -> None:
    """Write frames (height x width x 3, uint8, top row first) as a looping GIF.

    ``keep_colours`` are always in the palette, such as the pointer's black and white.
    """
    height, width = frames[0].shape[:2]
    palette = _palette(frames, list(keep_colours))
    table = _lookup(palette)
    indexed = [table[_keys(frame)] for frame in frames]

    data = bytearray(b"GIF89a")
    data += struct.pack("<HHBBB", width, height, 0xF7, 0, 0)
    data += palette.astype(np.uint8).tobytes()
    # Loop forever.
    data += b"\x21\xff\x0bNETSCAPE2.0\x03\x01\x00\x00\x00"

    previous = None
    pending_delay = 0
    last_delay_at = -1  # where the last frame's delay is stored
    for frame, delay in zip(indexed, delays_ms, strict=True):
        if previous is None:
            box = (0, 0, width, height)
        else:
            changed = np.argwhere(frame != previous)
            if not len(changed):
                pending_delay += delay
                continue
            (top, left), (bottom, right) = changed.min(axis=0), changed.max(axis=0) + 1
            box = (int(left), int(top), int(right - left), int(bottom - top))
        if pending_delay:
            # Unchanged frames were skipped: hold the last written frame longer.
            _add_delay(data, last_delay_at, pending_delay)
            pending_delay = 0
        left, top, w, h = box
        last_delay_at = len(data) + 4
        data += struct.pack("<BBBBHBB", 0x21, 0xF9, 4, 0x04, round(delay / 10), 0, 0)
        data += struct.pack("<BHHHHB", 0x2C, left, top, w, h, 0)
        data += _lzw(frame[top : top + h, left : left + w].tobytes())
        previous = frame
    if pending_delay:
        _add_delay(data, last_delay_at, pending_delay)
    data += b"\x3b"
    with open(path, "wb") as f:
        f.write(data)


def _add_delay(data: bytearray, at: int, extra_ms: int) -> None:
    """Lengthen the frame delay stored at ``at`` (in hundredths of a second)."""
    current = struct.unpack_from("<H", data, at)[0]
    struct.pack_into("<H", data, at, min(0xFFFF, current + round(extra_ms / 10)))
