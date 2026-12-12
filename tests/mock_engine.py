"""Synthetic tone fixture; not speech or quality evidence."""
import math
import json
import hashlib
import struct
import sys
import wave
from pathlib import Path

mode, input_file, output_file = sys.argv[1:]
text = Path(input_file).read_text(encoding="utf-8")
print("INPUT_TEXT=" + json.dumps(text, ensure_ascii=False))
if mode == "fail":
    sys.exit(3)
if mode == "timeout":
    import time
    time.sleep(10)
if mode == "bad":
    with open(output_file, "wb") as f:
        f.write(b"bad")
    sys.exit(0)
with wave.open(output_file, "wb") as w:
    w.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
    w.writeframes(b"".join(struct.pack("<h", int(3000 * math.sin(i * 0.1))) for i in range(16000)))
Path(output_file).with_suffix(".trace.json").write_text(
    json.dumps({"input_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest()}), encoding="utf-8")
