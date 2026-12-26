#!/usr/bin/env python3
"""Validate .nekomusic data; publish a deterministic read-only catalog."""
import argparse, collections, fractions, hashlib, json, pathlib, re, subprocess, sys, unicodedata

MAX_BYTES = 256 * 1024
MAX_EVENTS = 50_000
MAX_DURATION_MS = 60 * 60 * 1000
MAX_PER_OWNER = 100
MAX_NEW_FILES = 5
PATH = re.compile(r"songs/([1-9][0-9]{0,19})/([a-z0-9][a-z0-9-]{0,63})\.nekomusic\Z")
CONTROLS = {"SEMITONE", "PITCH_UP", "NATURAL_PITCH", "PITCH_DOWN"}

def fail(msg):
    raise ValueError(msg)

def git(*args):
    return subprocess.check_output(["git", *args], stderr=subprocess.DEVNULL)

def integer(v, lo, hi, label):
    if type(v) is not int or not lo <= v <= hi:
        fail(f"invalid {label}")
    return v

def obj(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            fail("duplicate JSON key")
        result[key] = value
    return result

def check_fields(value, allowed, required):
    if type(value) is not dict or not required <= value.keys() or value.keys() - allowed:
        fail("invalid JSON fields")

def digest(data):
    return hashlib.sha256(data).hexdigest()

def norm(s):
    return unicodedata.normalize("NFKC", s).casefold().strip()

def time_key(tick, tps):
    f = fractions.Fraction(tick, tps)
    return [f.numerator, f.denominator]

def validate(data):
    if not 1 <= len(data) <= MAX_BYTES: fail("max 256 KiB per file")
    v = json.loads(data.decode("utf-8"), object_pairs_hook=obj,
                   parse_constant=lambda _: fail("nonfinite number"))
    check_fields(v, {"title", "ticks_per_second", "timeline", "editor"}, {"title", "timeline"})
    title = v["title"]
    if type(title) is not str or not 1 <= len(title.strip()) <= 100 or len(title) > 100:
        fail("title must be 1-100 characters")
    if any(unicodedata.category(c).startswith("C") for c in title):
        fail("control characters not allowed in title")
    if not norm(title): fail("empty normalized title")
    tps = integer(v.get("ticks_per_second", 20), 1, 1000, "ticks_per_second")
    if "editor" in v:
        check_fields(v["editor"], {"bpm"}, set())
        if "bpm" in v["editor"]:
            bpm = v["editor"]["bpm"]
            if type(bpm) not in (int, float) or not 20 <= bpm <= 6000:
                fail("invalid editor BPM")
    timeline = v["timeline"]
    if type(timeline) is not list or not 1 <= len(timeline) <= MAX_EVENTS:
        fail("timeline must have 1-50000 events")
    prior, prior_end, end, count, events = -1, -1, 0, 0, []
    for e in timeline:
        if type(e) is not dict: fail("event must be object")
        tick = integer(e.get("tick"), 0, 2**31-1, "tick")
        if tick < prior: fail("events must be ordered")
        prior = tick
        if e.get("type") == "NOTE":
            check_fields(e, {"tick","type","keys","duration_ticks"}, {"tick","type","keys"})
            if type(e["keys"]) is not list or len(e["keys"]) != 1:
                fail("one key per note, no chords")
            key = integer(e["keys"][0],1,8,"key")
            dur = integer(e.get("duration_ticks",1),1,2**31-1,"duration")
            if tick < prior_end or tick + dur > 2**31-1: fail("overlap or tick overflow")
            prior_end = tick + dur
            end = max(end, prior_end)
            count += 1
            events.append(["N",time_key(tick,tps),key,time_key(dur,tps)])
        elif e.get("type") == "STATE_CHANGE":
            check_fields(e, {"tick","type","control"}, {"tick","type","control"})
            if type(e["control"]) is not str or e["control"] not in CONTROLS:
                fail("invalid tone control")
            end = max(end,tick)
            events.append(["S",time_key(tick,tps),e["control"]])
        else: fail("unsupported event type")
    if not count: fail("song must have a note")
    duration_ms = (end*1000 + tps-1)//tps
    if duration_ms > MAX_DURATION_MS: fail("song exceeds 60 minutes")
    canonical = json.dumps(events,separators=(",",":"),ensure_ascii=False).encode()
    return title.strip(), count, duration_ms, digest(canonical)

def tree(ref):
    for entry in git("ls-tree","-r","-z",ref,"--","songs").split(b"\0"):
        if not entry: continue
        info, raw = entry.split(b"\t",1)
        mode, typ, blob = info.decode("ascii").split()
        path = raw.decode("ascii")
        m = PATH.fullmatch(path)
        if not m or mode != "100644" or typ != "blob":
            fail("only ordinary songs/<github-id>/<slug>.nekomusic files allowed")
        size = int(git("cat-file","-s",blob))
        if not 1 <= size <= MAX_BYTES: fail(f"{path}: file too large or empty")
        data = git("cat-file","blob",blob)
        yield path,m.group(1),m.group(2),data

def catalog(ref, out=None):
    rows, owners, titles, fingerprints = [],collections.Counter(),set(),set()
    for path,owner,slug,data in tree(ref):
        try: title,count,ms,fingerprint = validate(data)
        except (ValueError,UnicodeError,RecursionError,TypeError) as exc: fail(f"{path}: {exc}")
        owners[owner] += 1
        if owners[owner] > MAX_PER_OWNER: fail(f"owner {owner}: more than 100 songs")
        name = (owner,norm(title))
        if name in titles: fail(f"{path}: duplicate title for owner")
        if fingerprint in fingerprints: fail(f"{path}: duplicate normalized note data")
        titles.add(name); fingerprints.add(fingerprint)
        rows.append({"id":f"{owner}/{slug}","owner_id":owner,"author":f"GitHub #{owner}",
                     "title":title,"note_count":count,"duration_ms":ms,"file":path,
                     "size_bytes":len(data),"sha256":digest(data)})
        if out is not None:
            target = out.joinpath(*path.split("/"))
            target.parent.mkdir(parents=True,exist_ok=True); target.write_bytes(data)
    rows.sort(key=lambda x:(norm(x["title"]),x["id"]))
    if out is not None:
        out.mkdir(parents=True,exist_ok=True)
        (out/"index.json").write_text(json.dumps({"schema_version":1,"songs":rows},
              ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    return rows

def pr(base, head, actor):
    if not re.fullmatch(r"[1-9][0-9]{0,19}",actor): fail("invalid authenticated PR author ID")
    diff=git("diff","--no-renames","--name-status","-z",base,head).split(b"\0")
    if diff[-1] == b"": diff.pop()
    if len(diff)%2: fail("invalid diff")
    new, total=0,0
    for i in range(0,len(diff),2):
        status,path=diff[i].decode("ascii"),diff[i+1].decode("ascii")
        m=PATH.fullmatch(path)
        if status not in ("A","M","D") or not m or m.group(1)!=actor:
            fail("PR may only add, edit or delete songs in its GitHub author's own directory")
        new += status == "A"; total += 1
    if total<1 or total>10 or new>MAX_NEW_FILES: fail("max 5 additions and 10 changes per PR")
    return catalog(head)

def main():
    p=argparse.ArgumentParser();p.add_argument("--head",default="HEAD")
    p.add_argument("--base");p.add_argument("--actor");p.add_argument("--out",type=pathlib.Path)
    a=p.parse_args()
    try:
        rows=pr(a.base,a.head,a.actor) if a.base and a.actor else catalog(a.head,a.out)
        print(f"PASS: {len(rows)} validated songs")
    except (ValueError,UnicodeError,RecursionError,subprocess.CalledProcessError,OSError,TypeError) as e:
        print(f"FAIL: {e}",file=sys.stderr);sys.exit(1)
if __name__=="__main__":main()
