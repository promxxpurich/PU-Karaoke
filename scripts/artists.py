"""แยกชื่อศิลปินจากชื่อคลิป YouTube — ใช้กับเมนู 🎤 ศิลปิน บนรีโมท (server.py ใส่ artists ใน /api/archive)

เพลงที่มี ft./feat./x หลายคน ได้ชื่อทุกคน (คนหลักก่อน แล้วตามด้วยคนที่ฟีท)
ลำดับความเชื่อ:
  1. info.json มี track + artists (YouTube Music ระบุให้) -> ใช้ตามนั้น
  2. แยกจากชื่อคลิป "ศิลปิน - เพลง" / "เพลง - ศิลปิน" / "ศิลปิน : เพลง" / "ศิลปิน 'เพลง'"
     ฝั่งไหนเป็นศิลปิน: ตรงกับชื่อช่อง > ฝั่งที่มีอักษรอังกฤษ (อีกฝั่งไม่มี) > ไทยทั้งคู่ = ขวา > อังกฤษทั้งคู่ = ซ้าย
     แล้ว group() กลับฝั่งให้ถ้าฝั่งที่เลือกไม่เคยเจอ แต่อีกฝั่งเป็นศิลปินที่เจอในเพลงอื่นแล้ว ("Reborn - Atom ชนกันต์")
  3. ไม่มีตัวคั่น -> ชื่อช่องที่ตรงศิลปินที่รู้จัก -> ชื่อศิลปินที่รู้จักที่อยู่ในชื่อคลิป -> ชื่อช่อง (ถ้าไม่ใช่ชื่อค่าย)
ไม่ได้ถูก 100% (ชื่อคลิปเขียนกันหลายแบบ) เดาไม่ได้ = ไม่ใส่ศิลปิน ดีกว่าใส่มั่ว

ลองดูผลกับคลังจริง: python3 scripts/artists.py  (อ่าน /api/archive ของเซิร์ฟเวอร์พอร์ต 8080 อย่างเดียว)
"""
import re
import unicodedata

_TH = re.compile(r"[฀-๿]")
_LAT = re.compile(r"[A-Za-z]")
# วงเล็บทุกแบบ — ข้างในเป็นป้าย (Official MV) หรือชื่อรอง (Winter Breeze) ไม่ใช่ศิลปินหลัก -> แทนด้วย ¦ (ตัดท่อน)
_BRK = re.compile(r"\[[^\]]*\]|【[^】]*】|「[^」]*」|『[^』]*』|\([^)]*\)|（[^）]*）|<[^>]*>")
_FEAT = re.compile(r"(?:^|(?<=[\s(\[]))(?:feat|ft|featuring)(?:\.|\s)\s*", re.I)
_FEAT_END = re.compile(r"[)\]】」|(\[【「『（]|\s[-–—]\s|//|\bprod\b", re.I)
_PROD = re.compile(r"\bprod(?:uced)?\.?\s*(?:by)?\b.*?(?=[)\]】」|]|$)", re.I)
_SEP = re.compile(r"\s+[-–—]+\s*|\s*[-–—]+\s+|\s*//\s*|\s+:\s*|(?<=\S):\s+"
                  r"|(?<=[A-Za-z0-9])-(?=[฀-๿])|(?<=[฀-๿])-(?=[A-Za-z0-9])")
_QUOTE = re.compile(r"^([^'\"“‘]{2,}?)\s+['\"“‘]")
_SPLIT = re.compile(r"\s*,\s*|\s*&\s*|(?<![Tt]he)\s+[xX×]\s+|\s+and\s+|\s*;\s*", re.I)
_SPLIT_NOAMP = re.compile(r"\s*,\s*|(?<![Tt]he)\s+[xX×]\s+|\s+and\s+|\s*;\s*", re.I)
# ป้ายท้ายชื่อที่ไม่ใช่ส่วนของชื่อศิลปิน
_TAIL = re.compile(r"\s+(?:อาร์\s?สยาม|official|music|records?|tv|ch|channel|lossless|audio|mv|m/v"
                   r"|lyrics?|video|cover|remix|live|session|hd|4k)\.?$", re.I)
# คำที่บอกว่าเป็นชื่อค่าย/ช่อง ไม่ใช่ชื่อศิลปิน
_LABEL = re.compile(r"official|records?|music|entertainment|\bent\b|channel|label|grammy|studio|team|cover"
                    r"|concert|\bvevo\b|\d", re.I)
_JUNK = re.compile(r"^(?:official|mv|m/v|audio|lyrics?|video|cover|remix|live|session|music|karaoke|คาราโอเกะ"
                   r"|เนื้อเพลง|ost\.?|demo|version|full|new single|single)$", re.I)


def key(name: str) -> str:
    """กุญแจรวมชื่อเดียวกัน: GAVIN:D / GAVIN.D / Gavin D -> gavind"""
    return re.sub(r"[\s\W_]+", "", name.lower())


def _clean(s: str) -> str:
    s = "".join(c for c in s if unicodedata.category(c) not in ("So", "Cf"))       # อีโมจิ / ตัวมองไม่เห็น
    s = " ".join(s.replace("\xa0", " ").split()).strip(" -–—|/:.,;'\"“”‘’!#¦")
    while True:
        t = _TAIL.sub("", s).strip(" -–—|/:.,")
        if t == s:
            break
        s = t
    return re.sub(r"^(?:เพลง|เนื้อเพลง|\d+\.)\s+", "", s)     # "เพลง กูว่าแล้ว" / "06. ..."


def _amp_only(s: str) -> bool:
    return "&" in s and not _SPLIT_NOAMP.search(s)


def _names(s: str, keep: frozenset = frozenset()) -> list[str]:
    """แยก "A, B & C x D" เป็นรายชื่อ — ชื่อคู่ที่มี & ที่เจอซ้ำหลายเพลง (keep) ไม่แยก เช่น Whal & Dolph"""
    s = re.sub(r"\s+cover\b.*$", "", s, flags=re.I)              # "Z9 Cover by TL2b"
    parts = [s] if _amp_only(s) and key(s) in keep else _SPLIT.split(s)
    out = []
    for p in parts:
        p = _clean(re.sub(r"\s+of\s+.*$", "", p, flags=re.I))     # "PEEMWASU OF BUS" -> PEEMWASU
        if len(key(p)) >= 2 and not _JUNK.match(p) and len(p) <= 40:
            out.append(p)
    return out


def _feats(title: str) -> tuple[str, list[str]]:
    """ตัดส่วนหลัง ft./feat. ออกมา (รวมที่อยู่ในวงเล็บ) คืน (ชื่อคลิปที่เหลือ, ข้อความชื่อคนที่ฟีท)"""
    out = []
    while True:
        m = _FEAT.search(title)
        if not m:
            return title, out
        e = _FEAT_END.search(title, m.end())
        end = e.start() if e else len(title)
        out.append(title[m.end():end])
        title = title[:m.start()] + " " + title[end:]


def _chan(uploader: str) -> str:
    return _clean(re.sub(r"\s*-\s*Topic$", "", uploader or "").strip())


def _has(side: str, who: str) -> bool:
    a, b = key(side), key(who)
    return len(b) >= 3 and len(a) >= 3 and (a == b or b in a or a in b)


def _first(side: str) -> str:
    """ท่อนแรกของฝั่ง (ก่อนวงเล็บ/ตัวคั่นถัดไป): "Pijika ¦ รักนี้หัวใจมีครีบ" -> Pijika"""
    for seg in side.split("¦"):
        seg = _SEP.split(seg, maxsplit=1)[0]
        if _clean(seg):
            return _clean(seg)
    return ""


def _raw(title: str, uploader: str = "") -> tuple[str, str, list[str]]:
    """(ข้อความฝั่งศิลปิน, ข้อความอีกฝั่ง, [ข้อความคนที่ฟีท]) — ยังไม่แยกเป็นรายชื่อ"""
    t = re.sub(r"\s*\|.*$", "", (title or "").replace("\xa0", " "))        # หลัง | เป็นป้าย/ชื่อค่าย
    t = re.sub(r"^\s*(?:\[[^\]]*\]|【[^】]*】)\s*", "", t)                    # [Official MV] นำหน้า
    t = _PROD.sub(" ", t)
    t, feats = _feats(t)
    t = " ".join(_BRK.sub(" ¦ ", t).split())
    parts = _SEP.split(t, maxsplit=1)
    if len(parts) == 2:
        L, R = _first(parts[0]), _first(parts[1])
        if L and R:
            ch = _chan(uploader)
            if ch and _has(L, ch) != _has(R, ch):
                left = _has(L, ch)
            elif bool(_LAT.search(L)) != bool(_LAT.search(R)):
                left = bool(_LAT.search(L))
            elif _TH.search(L) and _TH.search(R):
                left = bool(_LAT.search(L)) and not _LAT.search(R)   # ไทยทั้งคู่: "เพลง - ศิลปิน"
            elif _TH.search(R) != _TH.search(L):
                left = not _TH.search(L)                       # ฝั่งอังกฤษล้วนเป็นศิลปิน
            else:
                left = not (L == L.lower() and R.isupper())    # "my daisy - RISA NARISA" / ปกติ "Artist - Song"
            return (L, R, feats) if left else (R, L, feats)
    q = _QUOTE.match(t)                                   # BUS 'K' Lyric Video
    return (_first(q.group(1)) if q else ""), "", feats


def parse(title: str, uploader: str = "", yt: list | None = None,
          keep: frozenset = frozenset()) -> tuple[list[str], list[str]]:
    """คืน (รายชื่อศิลปิน, รายชื่อถ้ากลับฝั่ง) — รายชื่อว่าง = ไม่เจอตัวคั่น ให้ group() เดาจากชื่อที่รู้จัก/ช่อง"""
    if yt:
        # "วง Tea for three (ใหม่)" -> Tea for three
        names = [n for a in yt for n in _names(re.sub(r"^วง\s*", "", _BRK.sub(" ", str(a))))]
        if names:
            return list(dict.fromkeys(names)), []
    main, alt, feats = _raw(title, uploader)
    fn = [n for f in feats for n in _names(f, keep)]
    mn = _names(main, keep)
    if not mn:
        return list(dict.fromkeys(fn)) if fn else [], []
    return list(dict.fromkeys(mn + fn)), (list(dict.fromkeys(_names(alt, keep) + fn)) if alt else [])


def _count(lists) -> dict[str, dict[str, int]]:
    seen: dict[str, dict[str, int]] = {}         # key -> {สะกด: จำนวน}
    for names in lists:
        for n in names:
            seen.setdefault(key(n), {}).setdefault(n, 0)
            seen[key(n)][n] += 1
    return seen


def group(songs: list[dict]) -> dict[str, list[str]]:
    """songs = [{videoId, title, uploader, yt}] -> {videoId: [ชื่อศิลปิน]}
    ชื่อคนเดียวกันสะกดต่างกันรวมเป็นชื่อเดียว (GAVIN.D = GAVIN:D, silly fools candyman = silly fools)"""
    # ชื่อคู่ที่มี & ซึ่งเจอตั้งแต่ 2 เพลง = ชื่อวงเดียว ไม่แยก
    amp: dict[str, int] = {}
    for s in songs:
        main, _alt, feats = _raw(s.get("title") or "", s.get("uploader") or "")
        for x in [main] + feats:
            if _amp_only(x):
                amp[key(x)] = amp.get(key(x), 0) + 1
    keep = frozenset(k for k, c in amp.items() if c >= 2)

    parsed = {s["videoId"]: parse(s.get("title") or "", s.get("uploader") or "", s.get("yt"), keep)
              for s in songs}
    seen = _count(p[0] for p in parsed.values())
    # ฝั่งที่เลือกเป็นชื่อที่ไม่เคยเจอ แต่อีกฝั่งเป็นศิลปินที่เจอในเพลงอื่นแล้ว -> กลับฝั่ง
    for vid, (names, alt) in parsed.items():
        if alt and names and sum(seen[key(names[0])].values()) == 1 \
                and key(alt[0]) in seen and sum(seen[key(alt[0])].values()) >= 2:
            parsed[vid] = (alt, [])
    seen = _count(p[0] for p in parsed.values())

    for s in songs:
        names, _alt = parsed[s["videoId"]]
        if names and (s.get("yt") or _names(_raw(s.get("title") or "", s.get("uploader") or "")[0], keep)):
            continue                         # หาศิลปินหลักเจอแล้ว (ที่เหลือคือมีแค่คนฟีท / ไม่เจอเลย)
        ch = _chan(s.get("uploader") or "")
        ck = key(ch)
        hit = []
        if ck in seen:                       # "แสงสุดท้าย" ช่อง bodyslam
            hit = [ck]
        else:                                # "เรือเล็กควรออกจากฝั่ง Bodyslam Audio"
            tk = key(s.get("title") or "")
            hit = sorted((k for k in seen if len(k) >= 4 and k in tk), key=len, reverse=True)
            hit = [k for i, k in enumerate(hit) if not any(k in h for h in hit[:i])]
        if not hit and ch and len(ck) >= 2 and not _LABEL.search(s.get("uploader") or ""):
            seen.setdefault(ck, {}).setdefault(ch, 0)
            hit = [ck]                       # "less" ช่อง Olivia Rodrigo
        if hit:
            parsed[s["videoId"]] = ([max(seen[k], key=seen[k].get) for k in hit] + names, [])

    # นับใหม่ (ไม่รวมชื่อที่ขึ้นต้นเหมือนกัน — "Paper Planes" ไม่ใช่ PAPER)
    total = _count(p[0] for p in parsed.values())

    def disp(k):
        sp = total[k]
        # สะกดที่เจอบ่อยสุด เสมอกัน = ตัวพิมพ์ผสม > ตัวใหญ่ล้วน > ตัวเล็กล้วน แล้วสั้นกว่า
        return max(sp, key=lambda n: (sp[n], 2 if n not in (n.upper(), n.lower()) else int(n == n.upper()), -len(n)))
    return {vid: list(dict.fromkeys(disp(key(n)) for n in names)) for vid, (names, _a) in parsed.items()}


def song_key(title: str, uploader: str = "") -> str:
    """กุญแจชื่อเพลง (ตัดชื่อศิลปิน/ป้าย/วงเล็บ) ไว้จับว่าเป็นเพลงเดียวกันคนละคลิป (MV / lyric / audio)"""
    main, alt, _f = _raw(title, uploader)
    if alt:
        return key(alt)
    t = _BRK.sub(" ", _FEAT.split(re.sub(r"\s*\|.*$", "", title or ""))[0])
    return key(_clean(t))


# คลิปที่ไม่ใช่ตัวเพลงของศิลปินเอง (คนอื่นร้อง / เวอร์ชันดัดแปลง)
_NOT_ORIG = re.compile(r"cover|instrumental|slowed|sped\s*up|reverb|nightcore|8d\b|bass\s*boost|1\s*hour|ชั่วโมง"
                       r"|rehearsal|tutorial|reaction|ดนตรีล้วน", re.I)


def candidates(name: str, results: list[dict]) -> tuple[list[dict], list[dict]]:
    """ผลค้น YouTube ของศิลปิน -> (เพลงของเขาเอง, เพลงที่ไปร่วมร้อง) เรียงยอดวิวมากก่อน
    เก็บเฉพาะคลิปที่แยกชื่อแล้วมีคนนี้จริง (ชื่อสั้นอย่าง PUN / BUS ไม่ดึงเพลงคนอื่นมาปน), เพลงเดียวกันหลายคลิปเหลืออันที่วิวสูงสุด
    results = [{videoId, title, channel, views, ...}] — คืนรายการเดิมพร้อม artists, songKey"""
    k = key(name)
    best: dict[str, dict] = {}
    for r in results:
        t = r.get("title") or ""
        if _NOT_ORIG.search(t):
            continue
        names, alt = parse(t, r.get("channel") or "")
        if k not in [key(n) for n in names]:
            if k not in [key(n) for n in alt]:
                continue
            names = alt                          # "Reborn - Atom ชนกันต์": ค้นหา Atom อยู่ = ฝั่งขวาคือศิลปิน
        sk = song_key(t, r.get("channel") or "") or r["videoId"]
        it = {**r, "artists": names, "songKey": sk, "own": key(names[0]) == k}
        old = best.get(sk)
        if not old or (it["own"], it.get("views") or 0) > (old["own"], old.get("views") or 0):
            best[sk] = it
    items = sorted(best.values(), key=lambda x: -(x.get("views") or 0))
    return [x for x in items if x["own"]], [x for x in items if not x["own"]]


if __name__ == "__main__":
    import json, sys, urllib.request
    url = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8080/api/archive"
    items = json.load(urllib.request.urlopen(url))["results"]
    res = group([{"videoId": i["videoId"], "title": i["title"], "uploader": i.get("channel", "")} for i in items])
    for i in items:
        print(f'{", ".join(res[i["videoId"]]) or "—":40.40} | {i["title"][:70]}')
