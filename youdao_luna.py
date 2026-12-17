"""Run LunaTranslator's installed Youdao adapter with a small HTTP compatibility layer."""
import builtins
import json
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen
from engine import LUNA_ROOT


class TranslationSession:
    def post(self, url, *, params, cookies, headers, data):
        address = urlsplit(url)
        if (address.scheme, address.netloc, address.path) != (
            "https", "dict.youdao.com", "/dicttranslate"
        ):
            raise ValueError("Unexpected Youdao endpoint")
        request = Request(
            url + "?" + urlencode(params),
            data=urlencode(data).encode("utf-8"),
            headers={**headers, "Cookie": "; ".join(f"{k}={v}" for k, v in cookies.items())},
        )
        with urlopen(request, timeout=6) as response:
            payload = json.load(response)
        return SimpleNamespace(json=lambda: payload)


class TranslatorBase:
    srclang = "ko"
    tgtlang = "ja"
    proxysession = TranslationSession()


def adapter_import(name, *args, **kwargs):
    if name == "translator.basetranslator":
        return SimpleNamespace(basetrans=TranslatorBase)
    if name == "language":
        return SimpleNamespace(Languages=SimpleNamespace(Chinese="zh", TradChinese="cht"))
    return builtins.__import__(name, *args, **kwargs)


@lru_cache(maxsize=1)
def load_adapter(path, updated):
    namespace = {"__builtins__": {**vars(builtins), "__import__": adapter_import}}
    exec(compile(path.read_bytes(), str(path), "exec"), namespace)
    return namespace["TS"]()


def translate_youdao(text):
    path = LUNA_ROOT / "LunaTranslator/translator/youdaodict.py"
    return load_adapter(path, path.stat().st_mtime_ns).translate(text).strip()

