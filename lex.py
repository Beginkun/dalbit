import json, sqlite3, zipfile, sys, re
from pathlib import Path
from tempfile import TemporaryDirectory
root = Path(__file__).resolve().parent
db = sqlite3.connect(':memory:')
db.execute('create table if not exists words(word, pos, score, ja, zh, id primary key)')
def fields(obj, lang):
    if isinstance(obj,list):
        for item in obj:
            yield from fields(item,lang)
    if isinstance(obj,dict):
        if obj.get('lang')==lang and isinstance(obj.get('content'),str):
            yield obj.get('data',{}).get('class','plain'),obj['content']
        yield from fields(obj.get('content'), lang)

entries={}
for lang, archive in zip(('ja','zh'), sys.argv[1:3], strict=True):
    with zipfile.ZipFile(archive) as z:
        for name in z.namelist():
            if not name.startswith('term_bank_'): continue
            for word,reading,pos,form,score,content,num,tags in json.loads(z.read(name)):
                if not re.match('[가-힣]',word): continue
                values=list(fields(content,lang))
                gloss=[v for k,v in values if k=='lemma'] or [v for k,v in values if k in ('def','plain')]
                if not gloss: continue
                row=entries.setdefault((word,num),[word,pos,score,'','',word+':'+str(num)])
                row[3 if lang=='ja' else 4]=' / '.join(dict.fromkeys(gloss))[:300]
        (root/('KRDICT-'+lang+'.json')).write_bytes(z.read('index.json'))
db.executemany('insert or replace into words values (?,?,?,?,?,?)',entries.values())
db.execute('create index if not exists idx on words(word)')
db.commit()
with TemporaryDirectory(dir=root) as folder:
    staged = Path(folder, 'words.sqlite')
    output = sqlite3.connect(staged)
    try:
        db.backup(output)
    finally:
        output.close()
    staged.replace(root / 'words.sqlite')
print(f'Imported {len(entries):,} dictionary entries.')
