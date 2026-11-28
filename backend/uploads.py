"""Secure upload validation.

A file is accepted only if ALL of these hold:
  1. extension is on the allow-list
  2. size is within MAX_UPLOAD_MB (read in chunks, so a huge body is never held whole)
  3. the first bytes (magic number) match the extension, so a program renamed to .png fails
  4. it is stored in the database (never a public folder) and downloaded as an attachment
"""
import os
import re

from fastapi import HTTPException, UploadFile

MAX_BYTES = int(float(os.getenv("MAX_UPLOAD_MB", "5")) * 1024 * 1024)

# extension -> (content type, magic-number check)
ALLOWED = {
    ".png": ("image/png", lambda b: b.startswith(b"\x89PNG\r\n\x1a\n")),
    ".jpg": ("image/jpeg", lambda b: b.startswith(b"\xff\xd8\xff")),
    ".jpeg": ("image/jpeg", lambda b: b.startswith(b"\xff\xd8\xff")),
    ".pdf": ("application/pdf", lambda b: b.startswith(b"%PDF-")),
    ".docx": ("application/vnd.openxmlformats-officedocument.wordprocessingml.document",
              lambda b: b.startswith(b"PK\x03\x04")),
    ".txt": ("text/plain", lambda b: b"\x00" not in b),
}


def clean_filename(name: str) -> str:
    """Drop any folder part and unsafe characters (blocks ../ path tricks)."""
    name = os.path.basename((name or "").replace("\\", "/"))
    name = re.sub(r"[^A-Za-z0-9._ -]", "_", name).strip(" .")
    return name[:100] or "file"


async def save_upload(file: UploadFile) -> dict:
    name = clean_filename(file.filename)
    ext = os.path.splitext(name)[1].lower()
    if ext not in ALLOWED:
        raise HTTPException(415, "File type not allowed. Allowed: " + ", ".join(sorted(ALLOWED)))
    content_type, magic_ok = ALLOWED[ext]

    data = bytearray()
    while chunk := await file.read(64 * 1024):
        data.extend(chunk)
        if len(data) > MAX_BYTES:
            raise HTTPException(413, f"File too large (limit {MAX_BYTES // (1024 * 1024)} MB)")
    if not data:
        raise HTTPException(400, "File is empty")
    if not magic_ok(bytes(data[:1024])):
        raise HTTPException(415, "File content does not match its extension")

    return {"filename": name, "data": bytes(data), "content_type": content_type, "size": len(data)}
