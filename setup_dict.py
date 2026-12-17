from hashlib import sha256
from pathlib import Path
from subprocess import run
import sys
from tempfile import TemporaryDirectory
from urllib.request import urlopen

RELEASE = "https://github.com/Lyroxide/yomitan-ko-dic/releases/download/2.0.0/"
DICTIONARIES = {
    "KO-JA.KRDICT.-.no.examples.261203.zip": "176d272ecd8ef4926dc81755c8ed4dd51241ed4004133679187043229268870d",
    "KO-ZH.KRDICT.-.no.examples.261203.zip": "2157d6b868a9082b7d5e88f9408b4526560d508a5a21941b8da8dd98df4d3032",
}

with TemporaryDirectory() as folder:
    files = []
    for filename, expected in DICTIONARIES.items():
        print(f"Downloading {filename}", flush=True)
        with urlopen(RELEASE + filename, timeout=60) as response:
            data = response.read()
        if sha256(data).hexdigest() != expected:
            raise ValueError(f"Checksum mismatch for {filename}")
        archive = Path(folder, filename)
        archive.write_bytes(data)
        files.append(archive)
    run([sys.executable, str(Path(__file__).with_name("lex.py")), *files], check=True)

