from pathlib import Path
import os, sqlite3, sys, re
from functools import lru_cache
from dataclasses import dataclass

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'libs'))
from kiwipiepy import Kiwi

LUNA_ROOT = Path(os.environ.get('LUNA_TRANSLATOR_DIR') or ROOT.parent/'LunaTranslator')
HISTORY = LUNA_ROOT/'cache'/'history'
# Match visible spans so the popup points to the word form the player actually saw.
RULES = r"""
기 마련이다|기\s*마련이|～ものだ|通常会这样，带有理所当然的意味
-(으)ㄹ 뻔하다|{L}\s*뻔\s*했|～するところだった|差一点发生，最后没有发生
-려던 참이다|려던\s*참이|ちょうど～しようとしていた|正准备做某事
-(으)ㄴ/는/ㄹ 것 같다|(?:는|던|{N}|{L})\s*(?:것|거)\s*같|～みたいだ・気がする|表达猜测或主观感受
-아/어서 그런가|(?:아서|어서|해서|라서|여서|워서|져서|봐서|와서)\s*그런가|～だからかな|说话人在猜测原因
-잖아(요)|잖아(?:요)?|～じゃない・ほら|提醒对方一件双方应该知道的事
-지 않다|지\s*않(?:아|았|는|을|고|다|지|습|으)|～ない|否定前面的动作或状态，问句也可寻求认同
-고 싶다|고\s*싶[어었은지다고네겠으]|～たい|想做某事
-고 있다|고\s*있[어었는지다고네겠으습]|～ている|动作正在进行，或状态持续
-아/어 보다|(?:아|어|해)\s*(?:봐|보[자고았는니지다세면])|～てみる|试着做某事
-아/어 버리다|(?:아|어|해|워|려|쳐|져)\s*버(?:렸|리|려|린|릴)|～てしまう|动作彻底完成，语气可含遗憾或痛快
-아/어 주다|(?:아|어|해|워|려|쳐|져)\s*(?:주[었는지고다세면]|줘|줄|준|줬)|～てくれる・あげる|为某人做某事
-는 중이다|는\s*중이|～しているところ|正在做
-는 동안|는\s*동안|～している間|在某个动作持续期间
-기 전에|기\s*전에|～する前に|做某事之前
-기 때문에|기\s*때문|～ので|表示原因
때문에|때문(?:에|이|인)|～のため・せいで|指出原因
-(으)려고|려고|～しようと|表示打算或目的
-다가|다가(?=\s|$|[,.?!])|～していて・～したら|动作中断或转折，也可表示做完后出现意外结果
-았/었더니|[았었했]더니|～したら|做过之后发现的结果
-지만|지만(?=\s|$|[,?!])|～けれど|连接两件有转折的事
-거든요|거든(?:요)?(?=$|[.?!…“”])|～なんだよ|句尾补充理由或背景
-네요|네요|～ですね|说话时刚注意到的事
-는데|는데(?:요)?|～んだけど|交代背景，句尾可留给对方接话
-나 보다|나\s*보(?:다|네|지|군)|～ようだ|根据线索推测
-(으)ㄹ 수 있다|{L}\s*수\s*있|～できる|有能力或可能性
-(으)ㄹ 수 없다|{L}\s*수\s*없|～できない|无法做某事
-아/어야 하다|(?:아|어|해|워|여)야\s*(?:하|해|했|한|합)|～なければならない|表示必要
-아/어도 되다|(?:아|어|해|워|여)도\s*(?:되|돼|됩)|～てもいい|表示允许
-지 마|지\s*마(?:세요|라|요)?(?=$|[.?!,\s“”])|～しないで|请求或命令停止
-는 듯하다|(?:는|은|을|한|갈|올|듯한|날|던)\s*듯(?:이|한|해|하|했)|～かのようだ|看上去仿佛
-다 못해|다\s*못해|～のあまり|程度过强以至于发展到另一状态
-말고는|말(?:고는|곤)|～以外には|限定唯一例外
오랜만에|오랜만에|久しぶりに|隔了好久再次做
-는 건가|(?:는|은|던|한|인|할)\s*건가|～のかな|自问或确认情况
-고 나서|고\s*나서|～してから|先做完一件事再做另一件
-다고 하다|다고\s*(?:하|해|했|한)|～と言う|转述陈述句
-더라고요|더라고(?:요)?|～だったよ|回顾亲身见闻
-지요|(?:지요|죠)(?=[.?!…“”]|$)|～でしょう・よね|确认或表达共同认识
""".strip()
def syllables_with_final(index):
    return '['+''.join(chr(code) for code in range(0xAC00+index,0xD7A4,28))+']'

rules=[]
for line in RULES.splitlines():
    key=line.split('|',1)[0]
    pattern,ja,zh=line[len(key)+1:].rsplit('|',2)
    pattern=pattern.replace('{L}',syllables_with_final(8)).replace('{N}',syllables_with_final(4))
    rules.append((key, re.compile(pattern), ja, zh))

@dataclass(frozen=True)
class Item:
    word: str
    ja: str
    zh: str
    start: int
    end: int
    kind: str
    hanja: str = ''
    hanja_note: str = ''

def parse_entry(raw):
    lines=[s.strip() for s in raw.splitlines() if s.strip()]
    if not lines: return '', ''
    name=''
    if len(lines)>1 and re.fullmatch('[가-힣]{1,8}',lines[0]) and lines[1].startswith(('“','「','"')):
        name=lines.pop(0)
    text=' '.join(lines)
    match=re.match('^([가-힣]{1,6})(?=“)', text)
    if match:
        name=match[1]
        text=text[len(name):]
    return name,text

class Reader:
    def __init__(self,path):
        self.path=path
        self.offset=0
        self.partial=b''
        self.last=None

    def poll(self):
        size=self.path.stat().st_size
        if size<self.offset:
            self.offset=0
            self.partial=b''
            self.last=None
        if size==self.offset: return []
        initial=not self.offset
        with self.path.open('rb') as f:
            f.seek(max(size-32768,0) if initial else self.offset)
            data=self.partial+f.read()
            self.offset=f.tell()
        parts=re.split(rb'(?:\r?\n){2,}',data)
        self.partial=parts[-1][-16384:]
        result=[]
        for raw in parts:
            item=parse_entry(raw.decode('utf-8','ignore'))
            if not re.search('[가-힣]',item[1]) or item==self.last: continue
            if len(item[1])>1500: continue
            result.append(item)
            self.last=item
        return result[-1:] if initial else result

class Engine:
    def __init__(self,dbpath=ROOT/'study.sqlite'):
        self.kiwi=Kiwi(num_workers=1)
        self.lex=sqlite3.connect((ROOT/'words.sqlite').as_uri()+'?mode=ro',uri=True)
        self.has_hanja = any(column[1] == 'hanja' for column in self.lex.execute('PRAGMA table_info(words)'))
        self.db=sqlite3.connect(dbpath)
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS stats(word TEXT PRIMARY KEY, hits INTEGER DEFAULT 0,known INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS saved(word TEXT, ja TEXT, zh TEXT,sentence TEXT,speaker TEXT,source TEXT,created TEXT DEFAULT CURRENT_TIMESTAMP, UNIQUE(word,sentence));
        CREATE TABLE IF NOT EXISTS seen(source TEXT, pos INTEGER, sentence TEXT, PRIMARY KEY(source,pos,sentence));
        """)
        self.kiwi.tokenize('한글')

    @lru_cache(maxsize=4096)
    def lookup(self,word,pos):
        origin_column = 'hanja' if self.has_hanja else "''"
        rows=self.lex.execute(f'SELECT pos,ja,zh,{origin_column} FROM words WHERE word=? ORDER BY score DESC',(word,)).fetchall()
        pref={'VV':'动词','VA':'形容词','NNG':'名词','MAG':'副词','NP':'代词'}.get(pos[:3], '')
        rows.sort(key=lambda row: not row[0].startswith(pref))
        def gloss(i):
            senses=[v.strip() for row in rows[:3] for v in row[i].split(' / ') if v.strip()]
            return ' / '.join(list(dict.fromkeys(senses))[:4])
        origins = list(dict.fromkeys(row[3] for row in rows[:3]))
        hanja = '・'.join(origin for origin in origins if origin)
        note = ''
        if hanja and len(origins) > 1:
            notes = []
            for _, ja, zh, origin in rows[:3]:
                meaning = (ja or zh).split(' / ')[0]
                notes.append(f'{origin or "无汉字表记"}：{meaning}')
            note = '　'.join(dict.fromkeys(notes))
        return gloss(1),gloss(2),hanja,note

    @lru_cache(maxsize=128)
    def analyze(self,text):
        items=[]
        for key,pattern,ja,zh in rules:
            for m in pattern.finditer(text):
                if any(i.start<=m.start() and i.end>=m.end() for i in items): continue
                items.append(Item(key,ja,zh,m.start(),m.end(),'语法'))
        import kiwipiepy
        tokens=self.kiwi.tokenize(text,match_options=kiwipiepy.Match.ALL | kiwipiepy.Match.JOIN_V_SUFFIX | kiwipiepy.Match.JOIN_ADJ_SUFFIX)
        for t in tokens:
            if not t.tag.startswith(('N','V','M','IC','XR')): continue
            if t.tag in ('VCP','VCN','VX') or (t.tag=='NNB' and t.form in ('것','거','수','뻔','듯')): continue
            word=t.lemma
            ja,zh,hanja,note=self.lookup(word,t.tag)
            if not ja and not zh: continue
            items.append(Item(word,ja,zh,t.start,t.start+t.len,'单词',hanja,note))
        return items

    def record(self,source,pos,text,items):
        with self.db:
            if not self.db.execute('INSERT OR IGNORE INTO seen VALUES (?,?,?)',(source,pos,text)).rowcount: return
            self.db.executemany('INSERT INTO stats(word,hits) VALUES (?,1) ON CONFLICT(word) DO UPDATE SET hits=hits+1',[(w,) for w in {i.word for i in items}])

    def stats(self,item):
        return self.db.execute('SELECT hits,known FROM stats WHERE word=?',(item.word,)).fetchone() or (0,0)

    def save(self,item,sentence,speaker,source):
        with self.db:
            self.db.execute('INSERT OR IGNORE INTO saved(word,ja,zh,sentence,speaker,source) VALUES (?,?,?,?,?,?)',
                            (item.word,item.ja,item.zh,sentence,speaker,source))

    def toggle(self,item):
        with self.db:
            self.db.execute('INSERT INTO stats(word,known) VALUES (?,1) ON CONFLICT(word) DO UPDATE SET known=1-known',(item.word,))


