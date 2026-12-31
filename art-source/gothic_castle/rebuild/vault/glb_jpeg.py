"""Make the JPEGs that Blender embeds in a GLB readable for Godot.

Blender 5.3 writes an sRGB image's colour profile into the JPEG as chunk 0 of 1; the ICC rule counts from 1.
Godot's libjpeg-turbo calls that a "bad ICC marker", the image fails, and the material has no albedo texture.
strip() takes the profile out (sRGB is what glTF assumes anyway). Pixels, geometry and materials stay as they are.

    python3 glb_jpeg.py FILE.glb...        rewrites the files that need it
"""

import json
import struct
import sys


def clean(jpeg):
    """The JPEG without its ICC segments (APP2 "ICC_PROFILE")."""
    out, i = bytearray(jpeg[:2]), 2
    while jpeg[i + 1] != 0xDA:              # start of scan: only picture data from here
        end = i + 2 + struct.unpack(">H", jpeg[i + 2:i + 4])[0]
        if not (jpeg[i + 1] == 0xE2 and jpeg[i + 4:i + 15] == b"ICC_PROFILE"):
            out += jpeg[i:end]
        i = end
    return bytes(out + jpeg[i:])


def strip(path):
    """True if the file was changed."""
    with open(path, "rb") as f:
        data = f.read()
    size = struct.unpack("<I", data[12:16])[0]
    doc = json.loads(data[20:20 + size])
    blob = data[28 + size:]
    views = doc.get("bufferViews", [])
    images = {im["bufferView"] for im in doc.get("images", []) if im.get("mimeType") == "image/jpeg"}
    out, changed = bytearray(), False
    for i, v in enumerate(views):
        at = v.get("byteOffset", 0)
        part = blob[at:at + v["byteLength"]]
        if i in images:
            new = clean(part)
            changed = changed or new != part
            part = new
        v["byteOffset"], v["byteLength"] = len(out), len(part)
        out += part + b"\0" * (-len(part) % 4)
    if not changed:
        return False
    doc["buffers"][0]["byteLength"] = len(out)
    head = json.dumps(doc, separators=(",", ":")).encode()
    head += b" " * (-len(head) % 4)
    with open(path, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, 28 + len(head) + len(out)))
        f.write(struct.pack("<I4s", len(head), b"JSON") + head + struct.pack("<I4s", len(out), b"BIN\0") + out)
    return True


if __name__ == "__main__":
    for p in sys.argv[1:]:
        print("fixed" if strip(p) else "fine ", p)
