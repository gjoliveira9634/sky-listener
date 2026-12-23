"""Download only model assets, checking each file before enabling it."""

import shutil
from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen

BASE = "https://huggingface.co/Systran/faster-whisper-small/resolve/main/"
DEST = Path(__file__).resolve().parent / ".local" / "model"
FILES = {
    "config.json": "B55496AC7940A7AE47D2C01EAB40EDFD8701FEEC1229D9CCE3B40014383FB828",
    "tokenizer.json": "FB7B63191E9BB045082C79FD742A3106A12C99513AB30DF4A0D47FA6CB6FD0AB",
    "vocabulary.txt": "34CE3FE1C5041027B3F8D42912270993F986DBC4BB34CF27F951E34A1E453913",
    "model.bin": "3E305921506D8872816023E4C273E75D2419FB89B24DA97B4FE7BCE14170D671",
}


def valid(path, expected):
    if not path.is_file():
        return False
    digest = sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest().upper() == expected


def main():
    DEST.mkdir(parents=True, exist_ok=True)
    for name, expected in FILES.items():
        path = DEST / name
        if not valid(path, expected):
            print("Baixando", name, flush=True)
            tmp = path.with_suffix(".part")
            with urlopen(BASE + name, timeout=90) as src, tmp.open("wb") as f:
                shutil.copyfileobj(src, f)
            if not valid(tmp, expected):
                raise RuntimeError(
                    f"SHA-256 inesperado em {name}. Confira a versão do modelo."
                )
            tmp.replace(path)
        print("OK", name)


if __name__ == "__main__":
    main()
