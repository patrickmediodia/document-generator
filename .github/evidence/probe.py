"""Exercise the HTTP API from the isolated application's network namespace."""

import base64
import concurrent.futures
import hashlib
import io
import json
import pathlib
import sys
import time
import urllib.error
import urllib.request
import uuid
import zipfile

from app import config
from app.web import dependencies

phase, name, src, previous, count = sys.argv[1:]
keys = json.loads(previous)
data = pathlib.Path("/data")


def call(
    path: str,
    status: int,
    body: bytes | None = None,
    method: str = "GET",
    mime: str = "application/json",
) -> bytes:
    req = urllib.request.Request(
        "http://127.0.0.1:8000/api/" + path,
        data=body,
        method=method,
        headers={"Content-Type": mime},
    )
    try:
        with urllib.request.urlopen(req, timeout=57) as resp:
            assert resp.status == status, resp.status
            return resp.read()
    except urllib.error.HTTPError as exc:
        if exc.code == status:
            return exc.read()
        raise


for _ in range(200):
    try:
        call("health", 200)
        break
    except urllib.error.URLError:
        time.sleep(0.1)
else:
    raise RuntimeError("unhealthy")

if phase == "rollback":
    assert not (data / "gallery").exists() and (data / "gallery.key").is_file()

start = time.monotonic()
keys[name] = json.loads(
    call(
        "templates?filename=" + name + ".docx",
        201,
        base64.b64decode(src),
        "POST",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
)["id"]
print(
    name,
    "201 upload ms",
    round((time.monotonic() - start) * 1000, 1),
    file=sys.stderr,
)


def download(index: int) -> str:
    before = time.monotonic()
    kind = "documents" if index == 3 else "pdfs"
    code = 503 if count == "0" and index != 3 else 200
    body = json.dumps(
        {"answers": {"name:text": f"SecretAnswer{index}"}}
    ).encode()
    raw = call("templates/" + keys[name] + "/" + kind, code, body, "POST")
    print(
        f"{kind} {index} {code} ms {(time.monotonic() - before) * 1000:.1f}",
        file=sys.stderr,
    )
    if index == 3:
        assert b"SecretAnswer3" in zipfile.ZipFile(io.BytesIO(raw)).read(
            "word/document.xml"
        )
    return base64.b64encode(raw).decode()


if name == "Load":
    if phase != "base" and count != "0":
        for _ in range(700):
            if (data / "probe").exists():
                break
            time.sleep(0.1)
        else:
            raise RuntimeError("no blank")
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        print(json.dumps(list(pool.map(download, range(4)))))
    sys.exit()

store = dependencies.template_store.TemplateStore(
    dependencies.sqlite_adapter.database(data),
    dependencies.file_folder.FileFolder(data),
    config.read_library_limit(),
)
if phase == "candidate":
    from app.library import gallery

    worker = gallery.Gallery(store, data)
    for _ in range(500):
        if all(worker.read(uuid.UUID(k)) for k in keys.values()):
            break
        time.sleep(0.1)
    else:
        raise RuntimeError("gallery unavailable")
out = {}
for label, k in keys.items():
    uid = uuid.UUID(k)
    path = "templates/" + k
    record = out[label] = {
        "hash": hashlib.sha256(store.content(uid)).hexdigest()
    }
    if phase == "candidate":
        blank = worker.read(uid)
    call(path, 204, None, "DELETE")
    if phase == "candidate":
        assert worker.read(uid) is None
    call("recycle-bin/" + k + "/restore", 200, b"", "POST")
    body = b'{"answers":{"name:text":"SecretAnswer"}}'
    doc = call(path + "/documents", 200, body, "POST")
    xml = zipfile.ZipFile(io.BytesIO(doc)).read("word/document.xml")
    assert b"SecretAnswer" in xml and label.encode() in xml
    record["pdf"] = base64.b64encode(
        call(path + "/pdfs", 200, body, "POST")
    ).decode()
    if phase == "candidate":
        assert worker.read(uid) == blank
        record["blank"] = base64.b64encode(blank).decode()
    print(label, "delete 204 restore 200 Word 200 PDF 200", file=sys.stderr)
print(json.dumps([keys, out]))
