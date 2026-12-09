"""Fetches the two build tools chiaki-ng needs on this laptop into tv/third-party/tools (not kept in git).

protoc compiles chiaki's message format; the Python protobuf package runs nanopb's generator. Versions are pinned and
match each other (protoc 36.2 <-> protobuf 7.36.2). Run with: python -I fetch-tools.py
"""
import hashlib
import io
import pathlib
import subprocess
import sys
import urllib.request
import venv
import zipfile

PROTOC_URL = "https://github.com/protocolbuffers/protobuf/releases/download/v36.2/protoc-36.2-win64.zip"
PROTOC_SIZE = 3565086
PROTOC_SHA256 = "f0c128dc0d8492eceece83bb459a4c0e316764b929ffbf1aa416357fd644edd3"  # first download, 2026-12-04
PROTOBUF = "protobuf==7.36.2"

tools = pathlib.Path(__file__).resolve().parent / "tools"
protoc_dir = tools / "protoc"
venv_dir = tools / "venv"


def fetch_protoc() -> None:
    if (protoc_dir / "bin" / "protoc.exe").exists():
        print("protoc is there")
        return
    request = urllib.request.Request(PROTOC_URL, headers={"User-Agent": "efelingo-build"})
    data = urllib.request.urlopen(request, timeout=120).read(PROTOC_SIZE + 1)
    if len(data) != PROTOC_SIZE:
        sys.exit(f"protoc: unexpected size {len(data)}")
    if hashlib.sha256(data).hexdigest() != PROTOC_SHA256:
        sys.exit("protoc: the file is not the one fetched before")
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        for name in archive.namelist():
            target = (protoc_dir / name).resolve()
            if protoc_dir.resolve() not in target.parents and target != protoc_dir.resolve():
                sys.exit(f"protoc: unsafe path in archive: {name}")
        archive.extractall(protoc_dir)
    print("protoc ready")


def fetch_protobuf() -> None:
    python = venv_dir / "Scripts" / "python.exe"
    if not python.exists():
        venv.create(venv_dir, with_pip=True)
    subprocess.run([str(python), "-I", "-m", "pip", "install", "--disable-pip-version-check", "--only-binary=:all:", PROTOBUF],
                   check=True)
    print("protobuf ready")


tools.mkdir(exist_ok=True)
fetch_protoc()
fetch_protobuf()
