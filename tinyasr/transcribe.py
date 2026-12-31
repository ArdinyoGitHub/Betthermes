#!/usr/bin/env python3
"""Ses dosyasını TinyASR ile yazıya döker (Türkçe/İngilizce), metni stdout'a basar.

Kullanım: transcribe.py SES [auto|tr|en] [ÇIKTI_DOSYASI]
"""
import ctypes as C
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MODELS = ROOT / "models"
PACKS = {"tr": "tr-az.tzf", "en": "en-ru-uk.tzf"}

lib = C.CDLL(str(ROOT / "src/target/release/libtinyasr.so"))


def fn(name, res, *args):
    f = getattr(lib, name)
    f.restype, f.argtypes = res, args
    return f


ptr, s, n = C.c_void_p, C.c_char_p, C.c_size_t
load = fn("tinyasr_load_file", ptr, s, s, s, n)
set_threads = fn("tinyasr_set_threads", None, ptr, C.c_uint32)
file_new = fn("tinyasr_file_new", ptr, ptr, s, C.c_uint32, s, n)
file_push = fn("tinyasr_file_push", None, ptr, ptr, n)
file_finish = fn("tinyasr_file_finish", None, ptr)
file_next = fn("tinyasr_file_next", s, ptr)
lid_load = fn("tinylid_load", ptr, s, n)
lid_vad = fn("tinylid_set_vad", C.c_int32, ptr, s, n)
lid_detect = fn("tinylid_detect", C.c_int32, ptr, ptr, n, s, s, n, C.POINTER(C.c_float))


def detect(pcm, count):
    """'tr' veya 'en'; konuşma yoksa None."""
    model = (MODELS / "tinylid.bin").read_bytes()
    vad = (MODELS / "silero_vad.onnx").read_bytes()
    lid = lid_load(model, len(model))
    if not lid or lid_vad(lid, vad, len(vad)) != 0:
        sys.exit("tinylid yüklenemedi")
    out = C.create_string_buffer(32)
    found = lid_detect(lid, pcm, count, b"tr,en", out, len(out), C.byref(C.c_float()))
    return out.value.decode() if found == 1 else None


def emit(text, output):
    """Metni dosyaya ve stdout'a yazar."""
    if output:
        output.write_text(text + "\n", encoding="utf-8")
    print(text)


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    lang = sys.argv[2] if len(sys.argv) > 2 else "auto"
    if lang not in ("auto", *PACKS):
        sys.exit(f"desteklenmeyen dil: {lang}")

    output = Path(sys.argv[3]) if len(sys.argv) > 3 else None

    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-nostdin", "-i", sys.argv[1], "-f", "f32le", "-ac", "1", "-ar", "16000", "-"],
        check=True, stdout=subprocess.PIPE).stdout
    count = len(raw) // 4
    pcm = (C.c_float * count).from_buffer_copy(raw, 0)

    if lang == "auto":
        lang = detect(pcm, count)
        if lang is None:
            emit(".", output)  # sessizlik: boş çıktı hata sayılır, "." ise ses modunda süzülür
            return

    err = C.create_string_buffer(512)
    models = load(str(MODELS / PACKS[lang]).encode(), str(MODELS / "silero_vad.onnx").encode(), err, len(err))
    if not models:
        sys.exit(err.value.decode())
    set_threads(models, min(4, os.cpu_count() or 1))
    rec = file_new(models, lang.encode(), 0, err, len(err))
    if not rec:
        sys.exit(err.value.decode())

    words = []

    def drain():
        while (chunk := file_next(rec)) is not None:
            words.extend(w["text"] for w in json.loads(chunk))

    for i in range(0, count, 16000):
        size = min(16000, count - i)
        file_push(rec, C.byref(pcm, i * 4), size)
        drain()
    file_finish(rec)
    drain()
    emit(" ".join(words), output)


if __name__ == "__main__":
    main()
