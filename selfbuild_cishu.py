"""月读 · Optional local lookup for LunaTranslator's custom dictionary."""
from pathlib import Path
from cishu.cishubase import cishubase
import html
import json
import sqlite3
import time
import uuid

class MyCishu(cishubase):
    def search(self, word, sentence=None):
        path = Path(__file__).resolve().parents[2] / 'Dalbit' / 'lookup.sqlite'
        if not path.exists():
            return '请先打开月读伴读窗。'
        request = uuid.uuid4().hex
        db = sqlite3.connect(str(path),timeout=1)
        try:
            with db:
                db.execute('INSERT INTO requests VALUES (?,?,?,?,NULL)',
                           (request,word,sentence or word,time.time()))
            for _ in range(35):
                row = db.execute('SELECT answer FROM requests WHERE id=?',(request,)).fetchone()
                if row and row[0] is not None:
                    cards=[]
                    for term,ja,zh in json.loads(row[0]):
                        cards.append('<b>'+html.escape(term)+'</b><br>'+html.escape(ja)+'<br>'+html.escape(zh))
                    return '<hr>'.join(cards) or '没有匹配的词条。'
                time.sleep(0.06)
            return '请确认月读伴读窗正在运行。'
        finally:
            with db:
                db.execute('DELETE FROM requests WHERE id=?',(request,))
            db.close()

