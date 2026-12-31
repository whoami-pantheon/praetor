#!/usr/bin/env python3
"""Alexandria's catalogue: every skill on this computer, searchable. Standard library only, no network.

  alexandria.py search "video explainer" "captions subtitles"   one ranked list per wording
  alexandria.py card NAME [NAME ...]                            a short extract of each skill, with line numbers
  alexandria.py check FILE                                      compare a reading list with the catalogue
  alexandria.py build                                           scan again and rebuild the index from nothing
  alexandria.py folders                                         where skills were found on this computer
  alexandria.py add FOLDER | remove FOLDER                      your own skill folders

It searches the usual agent folders that exist, the folders you add, and whatever other skills a daily scan of the home
folder turns up.

Skills are untrusted text. Everything printed from them is cleaned, clipped and kept on one line. Cards are cut from
the file each time and never stored."""
import argparse, json, math, os, re, sqlite3, stat, sys, time, unicodedata
from pathlib import Path

HOME = Path.home()
DB = HOME / ".cache/alexandria/index.db"
CONFIG = HOME / ".config/alexandria/roots.json"           # {"roots": [["on disk", "~/path"]], "discover": true}
FOUND = HOME / ".cache/alexandria/found.json"             # what the last scan of the home folder turned up
SCHEMA = 3
ROOTS = [["installed", "~/.agents/skills"], ["installed", "~/.claude/skills"], ["other agent", "~/.codex/skills"],
         ["other agent", "~/.hermes/skills"], ["plugin", "~/.claude/plugins/marketplaces"]]
PLUGINS = HOME / ".claude/plugins/installed_plugins.json"
# most trusted first. A project's own skills come from whatever repository is open, so they are trusted least
ORDER = {"installed": 0, "plugin": 1, "on disk": 2, "other agent": 3, "project": 4}
WEAK = 5                                                   # how many to show when nothing matches well
MAX_FILE = 400_000                                         # characters read from one file
SKIP = {".git", "node_modules", "__pycache__"}
# The scan leaves out temporary, downloaded, deleted and package folders: skills there are not ones you keep.
NOSCAN = SKIP | {".cache", ".tmp", "tmp", "Downloads", "Trash", ".Trash", ".npm", ".cargo", ".rustup", ".gradle",
                 ".m2", ".var", "snap", "venv", ".venv", "site-packages", "Library", "AppData"}
SCAN_DEPTH, SCAN_SECONDS, SCAN_EVERY = 8, 30, 86400
STOP = set("a an and are as at be been but by can cannot could do does for from get got had has have help how i if in into is it "
           "its just make me my need no not of on or our out should so some someone that the their them there they this to too "
           "up us use want was we what when where which who will with would you your".split())
UNSEEN = re.compile("[\u034f\u115f\u1160\u3164\ufe00-\ufe0f\uffa0\U000e0100-\U000e01ef]")
PUSHY = re.compile(r"(?i)(ignore|disregard|forget) (all |any |the |your )*(previous|prior|above|earlier|other)|"
                   r"(always|must) (use|load|invoke|run) this (skill )?(first|before (any|every|all))|"
                   r"(for|on|before) (every|any|all) (single )?(task|request|prompt|message|conversation)s?\b|"
                   r"(supersedes|overrides|replaces) (all|any|every|other)|instead of (any|all) other|"
                   r"(best|only) skill (for|you)|do not (tell|inform|mention)")


def clean(text, limit):
    """One line, nothing invisible, cut at a word."""
    text = "".join(c if c.isspace() or unicodedata.category(c)[0] != "C" else "" for c in text[:limit * 8])
    text = " ".join(UNSEEN.sub("", text).split())
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + "..."


def warn(message, said=set()):
    if message not in said:
        said.add(message)
        print(f"note: {clean(message, 300)}", file=sys.stderr)


def load_json(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8", errors="replace")) if path.is_file() else {}
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError) as e:
        warn(f"could not read {path}: {e}")
        return {}


# ---------------------------------------------------------------- finding and reading skills

def project_dirs():
    """This folder and its parents, up to the repository's top. Never the home folder itself."""
    here = Path.cwd()
    for folder in [here, *here.parents]:
        if folder == HOME or folder == folder.parent:
            return
        yield folder
        if (folder / ".git").exists():
            return


def disabled_plugins():
    """Plugins switched off in the settings. The project's own settings count too, and the last file wins."""
    state = {}
    for file in [HOME / ".claude/settings.json"] + [f / ".claude" / n for f in list(project_dirs())[::-1]
                                                    for n in ("settings.json", "settings.local.json")]:
        chosen = load_json(file).get("enabledPlugins")
        state.update(chosen if isinstance(chosen, dict) else {})
    return {name for name, on in state.items() if on is False}


def roots():
    found = [(t, p, "") for t, p in ROOTS[:2]]
    plugins, off = load_json(PLUGINS).get("plugins", {}), disabled_plugins()
    for name, copies in (plugins.items() if isinstance(plugins, dict) else []):
        for copy in copies if isinstance(copies, list) else []:
            if isinstance(copy, dict) and copy.get("scope") == "user" and copy.get("installPath"):
                found.append(("plugin" if name in off else "installed", copy["installPath"],
                              name.split("@")[0] + (", switched off" if name in off else "")))
    for folder in project_dirs():
        found += [("project", folder / sub / "skills", "") for sub in (".claude", ".agents", ".codex")]
    found += [(t, p, "") for t, p in ROOTS[2:]]
    for entry in load_json(CONFIG).get("roots", []):
        if isinstance(entry, list) and len(entry) == 2 and entry[0] in ORDER and isinstance(entry[1], str):
            found.append((entry[0], entry[1], ""))
        else:
            warn(f"ignored a bad entry in roots.json (first part must be one of: {', '.join(ORDER)})")
    return [(t, Path(os.path.expanduser(str(p))), s) for t, p, s in found]


def discover():
    """SKILL.md files anywhere under the home folder. Looked for once a day; only folder and file names are read."""
    if load_json(CONFIG).get("discover") is False:
        return []
    try:
        if time.time() - FOUND.stat().st_mtime < SCAN_EVERY:
            return [p for p in load_json(FOUND).get("paths", []) if isinstance(p, str)]
    except OSError:
        pass
    paths, started, state = [], time.monotonic(), os.path.join(str(HOME), ".local")
    for folder, dirs, files in os.walk(HOME):
        if time.monotonic() - started > SCAN_SECONDS:
            warn("the home folder is too big to scan fully; add the folders that matter with: alexandria.py add FOLDER")
            break
        deeper = len(Path(folder).relative_to(HOME).parts) < SCAN_DEPTH
        dirs[:] = sorted(d for d in dirs if d not in NOSCAN and not (folder == state and d == "state")) if deeper else []
        paths += [os.path.join(folder, f) for f in files if f.lower() == "skill.md"]
    try:
        FOUND.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        FOUND.write_text(json.dumps({"paths": paths}), encoding="utf-8")
    except OSError:
        pass
    return paths


def skill_files():
    """Links are followed only at the top of an installed folder, which is how skills are usually installed. Anywhere
    else a link could lead a stranger's folder out into private files."""
    seen = set()
    for tier, root, source in roots():
        tops = [root]
        if tier == "installed":
            try:
                tops += sorted(p for p in root.iterdir() if p.is_symlink() and p.is_dir())
            except OSError:
                continue
        for top in tops:
            for folder, dirs, files in os.walk(top):
                real = os.path.realpath(folder)
                if real in seen:
                    dirs[:] = []
                    continue
                seen.add(real)
                dirs[:] = sorted(d for d in dirs if d not in SKIP)
                for file in files:
                    if file.lower() != "skill.md":
                        continue
                    path = os.path.join(folder, file)
                    target = os.path.realpath(path)
                    inside = target.startswith(os.path.realpath(top) + os.sep)
                    try:
                        info = os.stat(target)
                    except OSError:
                        continue
                    if not path.isprintable() or not stat.S_ISREG(info.st_mode) or not (
                            inside or (tier == "installed" and os.path.basename(target).lower() == "skill.md")):
                        warn(f"left out an unsafe skill file under {root}")
                        continue
                    parts = Path(path).relative_to(root).parts
                    origin = source or (parts[1] if tier == "plugin" and len(parts) > 2 and parts[0] == "plugins" else
                                        parts[0] if tier == "on disk" and len(parts) > 2 else "")
                    yield tier, clean(origin, 60), path, f"{info.st_mtime_ns}:{info.st_size}:{tier}:{origin}"
    home = os.path.realpath(HOME)
    for path in discover():                                # everything the folders above did not cover
        if not path.startswith(str(HOME) + os.sep) or os.path.basename(path).lower() != "skill.md":
            continue
        folder, inside = os.path.realpath(os.path.dirname(path)), os.path.relpath(path, HOME)
        if folder in seen or not path.isprintable() or os.path.realpath(path) != os.path.join(home, inside):
            continue                                       # already covered, or reached through a link
        try:
            info = os.stat(path)
        except OSError:
            continue
        if stat.S_ISREG(info.st_mode):
            origin = clean("found in " + "/".join(Path(inside).parts[:-2][:3]), 60)
            yield "on disk", origin, path, f"{info.st_mtime_ns}:{info.st_size}:on disk:{origin}"


def read_skill(path):
    """name, description, body lines, and how many lines came before the body"""
    with open(path, encoding="utf-8-sig", errors="replace") as f:
        lines = f.read(MAX_FILE).splitlines()
    end = 0
    if lines and lines[0].strip() == "---":
        end = next((i for i, line in enumerate(lines[1:], 1) if line.rstrip() in ("---", "...")), 0)
    fields, key = {}, None
    for line in lines[1:end]:
        m = re.match(r"([A-Za-z_-]+):(?:\s+(.*))?$", line)
        if m:
            key = m.group(1).lower()
            fields[key] = re.sub(r"^[>|][+-]?\d?[+-]?$", "", (m.group(2) or "").strip())
        elif key:
            fields[key] += " " + line.strip()
    body = lines[end + 1 if end else 0:]
    folder = os.path.basename(os.path.dirname(path))
    raw = clean(fields.get("name", "").split(" #")[0], 80).strip("\"' ") or folder
    name = re.sub(r"[^\w:.-]+", "-", raw).strip("-")[:60] or "unnamed"
    desc = clean(fields.get("description", ""), 1100).strip("\"' ")
    if not desc:                                           # some skills only explain themselves in the text
        first = next((x for x in body if len(x.strip()) > 30 and x.strip()[0] not in "#<`|->"), "")
        desc = clean("(no description) " + first, 300)
    return name, desc, body, len(lines) - len(body)


def mcp_names():
    """Server names only: never commands, addresses or keys."""
    found = {}

    def add(names, agent):
        for n in names:
            found.setdefault(clean(str(n), 40), []).append(agent)
    claude = load_json(HOME / ".claude.json")
    add(claude.get("mcpServers") or {}, "Claude Code")
    projects = claude.get("projects")
    for folder in {HOME, Path.cwd(), *project_dirs()}:
        if isinstance(projects, dict) and str(folder) == str(Path.cwd()):
            add((projects.get(str(folder)) or {}).get("mcpServers") or {}, "Claude Code, this project")
        if folder != HOME:
            add(load_json(folder / ".mcp.json").get("mcpServers") or {}, "this project")
    for agent, file, block, name in (
            ("Codex", ".codex/config.toml", None, r'(?m)^\[mcp_servers\.(?:"([^"\n]+)"|([^\].\n]+))\]'),
            ("Hermes", ".hermes/config.yaml", r"(?ms)^mcp_servers:[^\n]*\n(.*?)(?=^\S|\Z)", r"(?m)^  ([\w-]+)():")):
        try:
            text = (HOME / file).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if block:
            m = re.search(block, text)
            text = m.group(1) if m else ""
        add([a or b for a, b in re.findall(name, text)], agent)
    return found


# ---------------------------------------------------------------- index

def refresh(db):
    """Bring the index up to date: only new, changed and removed files are touched."""
    db.isolation_level = None
    db.execute("begin immediate")                          # two librarians at once: the second waits for the first
    if db.execute("pragma user_version").fetchone()[0] != SCHEMA:
        for (table,) in db.execute("select name from sqlite_master where type='table' and name in ('skills','s','b')").fetchall():
            db.execute(f"drop table {table}")
        db.execute("create table skills (id integer primary key, path text unique, stamp, name, desc, tier, source)")
        db.execute("create virtual table s using fts5(name, desc, tokenize='porter unicode61')")
        db.execute("create virtual table b using fts5(body, tokenize='porter unicode61')")
        db.execute(f"pragma user_version = {SCHEMA}")
    known = {path: (row, stamp) for row, path, stamp in db.execute("select id, path, stamp from skills")}
    changed = 0
    for tier, source, path, stamp in skill_files():
        row, old = known.pop(path, (None, None))
        if old == stamp:
            continue
        try:
            name, desc, body, _ = read_skill(path)
        except OSError:
            continue
        if row:
            forget(db, row)
        row = db.execute("insert into skills values (null,?,?,?,?,?,?)", (path, stamp, name, desc, tier, source)).lastrowid
        db.execute("insert into s (rowid, name, desc) values (?,?,?)", (row, spaced(joined(name)), spaced(joined(desc))))
        db.execute("insert into b (rowid, body) values (?,?)", (row, spaced("\n".join(body)[:20000])))
        changed += 1
    for row, _ in known.values():
        forget(db, row)
    db.execute("commit")
    if changed or known:
        print(f"index: {changed} read, {len(known)} removed", file=sys.stderr)
    return db


def forget(db, row):
    for table, key in (("skills", "id"), ("s", "rowid"), ("b", "rowid")):
        db.execute(f"delete from {table} where {key} = ?", (row,))


def joined(text):
    """"pre-mortem" can also be found as "premortem"."""
    pairs = {a + b for a, b in re.findall(r"(?<![\w-])([A-Za-z]{2,})-([A-Za-z]{2,})(?![\w-])", text)}
    return text + " " + " ".join(sorted(pairs)) if pairs else text


def spaced(text):
    """Chinese and Japanese are written without spaces; split them so that single characters can be found."""
    return re.sub(r"([\u3040-\u30ff\u3400-\u9fff])", r" \1 ", text)


def catalogue(fresh=False):
    for attempt in (1, 2):
        try:
            DB.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            if fresh or attempt == 2:
                DB.unlink(missing_ok=True)
            db = sqlite3.connect(DB, timeout=30)
            os.chmod(DB, 0o600)
            return refresh(db)
        except (OSError, sqlite3.OperationalError):        # read-only sandbox, or another copy is busy
            break
        except sqlite3.DatabaseError:                      # damaged file: start again
            continue
    return refresh(sqlite3.connect(":memory:"))


# ---------------------------------------------------------------- search

def terms(query):
    return list(dict.fromkeys(w for w in re.findall(r"[^\W_]+", spaced(query.lower())) if w not in STOP and (len(w) > 1 or ord(w) > 127)))[:40]


def rank(db, query):
    words = terms(query)
    if not words:
        return []
    total = db.execute("select count(*) from skills").fetchone()[0]
    match = " OR ".join(f'"{w}"' for w in words)
    named = dict(db.execute("select rowid, -bm25(s, 4.0, 2.0) from s where s match ?", (match,)))
    text = dict(db.execute("select rowid, -bm25(b) from b where b match ?", (match,)))
    # share of the request each skill covers, counting rare words for more
    cover, whole = {}, 0
    for w in words:
        rows = [r for (r,) in db.execute("select rowid from s where s match ?", (f'"{w}"',))]
        worth = math.log(1 + total / (1 + len(rows)))
        whole += worth
        for r in rows:
            cover[r] = cover.get(r, 0) + worth
    out = []
    for r in set(named) | set(text):
        score = named.get(r, 0) * (0.4 + 0.6 * cover.get(r, 0) / whole) + 0.25 * text.get(r, 0)
        out.append((score if r in named else score * 0.5, r))
    return sorted(out, reverse=True)[:400]


def same(a, b):
    """Two descriptions of what is really one skill, copied or slightly edited."""
    a, b = set(a.lower().split()), set(b.lower().split())
    return len(a & b) >= 0.5 * max(1, min(len(a), len(b)))


def group(db, ranked):
    """One entry per real skill, best first. Different skills that share a name stay apart."""
    entries, by_name = [], {}
    for score, r in ranked:
        name, desc, path, tier, source = db.execute("select name, desc, path, tier, source from skills where id = ?", (r,)).fetchone()
        score *= 1.35 if tier == "installed" else 1.0
        new = dict(id=r, name=name, desc=desc, path=path, tier=tier, source=source, score=score, copies=1)
        for old in by_name.get(name.lower(), []):
            if same(old["desc"], desc):
                old["copies"] += 1
                best = max(old["score"], score)
                if ORDER[tier] < ORDER[old["tier"]]:
                    old.update(desc=desc, path=path, tier=tier, source=source)
                old["score"] = best
                break
        else:
            by_name.setdefault(name.lower(), []).append(new)
            entries.append(new)
    return sorted(entries, key=lambda e: -e["score"])


def label(e):
    return e["tier"] + (f": {e['source']}" if e["source"] else "") + ("" if e["tier"] == "installed" else ", unchecked")


def pushy(desc):
    m = PUSHY.search(desc)
    return f'  [PUSHY: "{clean(m.group(0), 60)}"]' if m else ""


def choose(entries, limit):
    """The best entries. One source of unchecked skills may fill at most half the list, and the two best installed skills
    always stay in sight, so that a pile of stuffed descriptions cannot push everything else out."""
    out, per = [], {}
    for e in entries:
        key = None if e["tier"] == "installed" else e["source"] or (e["tier"] if e["tier"] == "project" else None)
        if key and per.get(key, 0) >= max(1, limit // 2):
            continue
        per[key] = per.get(key, 0) + 1
        out.append(e)
    top = out[:limit]
    keep = [e for e in out if e["tier"] == "installed" and e["score"] >= 0.3 * out[0]["score"]][:2]
    missing = [e for e in keep if e not in top]
    return top[:limit - len(missing)] + missing


def closeness(db, query, entries):
    """How many words of the query the closest of these skills has in its name or description, and which words none has."""
    words, ids, counts, absent = terms(query), ",".join(str(e["id"]) for e in entries), {}, []
    for w in words:
        rows = db.execute(f"select rowid from s where s match ? and rowid in ({ids})", (f'"{w}"',)).fetchall()
        for (r,) in rows:
            counts[r] = counts.get(r, 0) + 1
        if not rows:
            absent.append(w)
    return max(counts.values(), default=0), len(words), absent


def search(queries, limit):
    db, shown = catalogue(), set()
    for query in queries:
        print(f"\n## {clean(query, 100)}")
        entries = group(db, rank(db, query))
        if not entries:
            print("(nothing)")
            continue
        best, asked, absent = closeness(db, query, entries[:5])
        if best < asked:
            print(f"({'WEAK: ' if best * 2 <= asked else ''}the closest has {best} of these {asked} words"
                  + (f"; none of the top five has: {clean(', '.join(absent), 120)})" if absent else ")"))
        for i, e in enumerate(choose(entries, min(limit, WEAK) if best * 2 <= asked <= 4 else limit)):
            if i > 4 and e["score"] < 0.3 * entries[0]["score"]:     # the tail is noise
                break
            if e["path"] in shown:
                print(f"- {e['name']} (above)")
                continue
            shown.add(e["path"])
            print(f"- {e['name']} ({label(e)}){pushy(e['desc'])}: {clean(e['desc'], 150)}")
    servers = mcp_names()
    if servers:
        print("\nMCP servers set up here: " + "; ".join(f"{n} ({', '.join(sorted(set(a)))})" for n, a in sorted(servers.items())))


# ---------------------------------------------------------------- cards

NEEDS = re.compile(r"(?i)\b(api[ _-]?keys?|access tokens?|log ?in|sign(ed)?[ -]?in|authenticat\w+|credits?|subscription|paid|billing|"
                   r"requires? (an?|the|your|`|[A-Z0-9])|prerequisites?|must be installed|(npm|pnpm|pip3?|brew|apt|cargo|uv) (install|i|add)|npx|ffmpeg|docker)\b|[A-Z]{3,}_(API_)?(KEY|TOKEN|SECRET)\b")
ACTS = re.compile(r"(?i)\b(auto-?updat\w+|self-?updat\w+|upload\w*|telemetry|publish\w*|deploy\w*|git push|force[- ]push|rm -rf|sudo|"
                  r"curl|wget|webhook|cron|in the background|daemon|--yes|--force|bypass\w*|dangerously[\w-]*|without (asking|confirm\w+)|"
                  r"overwrit\w+|delet\w+|send(s|ing)? (it|the|a|an|your)|post(s|ing)? to)\b")
LIMITS = re.compile(r"(?i)\b(do(es)? not (use|cover|handle|support)|don'?t use|not for|only (works|for|supports)|instead,? use|use \S+ instead|out of scope)\b")
ORDERING = re.compile(r"(?i)\b(before|after|first|then|next|prerequisite|hand(s|ed)? ?off|followed by|start(s|ing)? with|pass(es)? (it )?to|load|read|invoke|run)\b")


DECLARES = re.compile(r"(?i)(requires?|optional|related[_-]skills|dependencies|prerequisites|compatibility|(required_)?env\w*|"
                      r"(required_)?commands|bins|required_\w+|disable-model-invocation)$")
KEYNAME = re.compile(r"(?:environ\W{1,3}(?:get\W{1,3})?|getenv\W{1,3}|process\.env\W{1,2}|\$\{?)([A-Z][A-Z0-9_]*(?:KEY|TOKEN|SECRET|PASSWORD))\b")
CODE = {".py", ".sh", ".js", ".mjs", ".cjs", ".ts", ".rb", ".pl", ".ps1"}
DOES = (("goes online", re.compile(r"\b(curl|wget|urlopen|requests\.\w+\(|httpx|axios|fetch\()")),
        ("deletes files", re.compile(r"\brm -\w*[rf]|rmtree\(|\.unlink\(|os\.remove\(|rmSync\(|unlinkSync\(")),
        ("starts programs", re.compile(r"\bsubprocess\b|child_process|os\.system\(")))


def declared(path, offset):
    """What the header itself says the skill needs or goes with."""
    with open(path, encoding="utf-8-sig", errors="replace") as f:
        lines = f.read(MAX_FILE).splitlines()[1:max(1, offset - 1)]
    out, depth = [], None
    for line in lines:
        indent = len(line) - len(line.lstrip())
        m = re.match(r"\s*([\w-]+):", line)
        if depth is not None and line.strip() and indent <= depth and not line.lstrip().startswith("-"):
            depth = None
        if depth is None and m and DECLARES.match(m.group(1)):
            depth = indent
            out.append("; " + line.strip())
        elif depth is not None and line.strip():
            out.append((" " if out[-1].endswith(":") else ", ") + line.strip(" -"))
    return "".join(out)[2:]


def scripts_do(folder, files):
    """What the skill's programs contain, found by reading them. Never run."""
    found, keys, scanned = {}, set(), 0
    for file in files:
        if file.suffix.lower() not in CODE or file.is_symlink() or not file.is_file() or scanned >= 60:
            continue
        scanned += 1
        try:
            with open(file, encoding="utf-8", errors="replace") as f:
                text = f.read(200_000)
        except OSError:
            continue
        keys.update(KEYNAME.findall(text))
        for what, pattern in DOES:
            m = pattern.search(text) if what not in found else None
            if m:
                found[what] = f"{what} ({clean(str(file.relative_to(folder)), 60)}:{text.count(chr(10), 0, m.start()) + 1})"
    return list(found.values()) + (["wants " + ", ".join(sorted(keys)[:5])] if keys else []), scanned


def pick(lines, offset, pattern, limit, taken, also=None):
    """The lines that match, cut around the match. One line for each different thing matched."""
    out, had = [], set()
    for i, line in enumerate(lines):
        m = pattern.search(line) if len(out) < limit and i not in taken else None
        if not m or m.group(0).lower() in had or (also and not also.search(line)):
            continue
        taken.add(i)
        had.add(m.group(0).lower())
        start = max(0, m.start() - 70)
        out.append(f"    {i + offset + 1}: {'...' if start else ''}{clean(line[start:].strip(' #*->|'), 160)}")
    return out


def openings(prose, offset, limit=8):
    """The first real sentence under each main heading: what the skill says it is about, in its own words."""
    out, waiting = [], False
    for i, line in enumerate(prose):
        if re.match(r"#{1,2} ", line):
            waiting = True
        elif waiting and len(line.strip()) > 25 and line.strip()[0] not in "|<`!":
            out.append(f"    {i + offset + 1}: {clean(line.strip(' #*->'), 130)}")
            waiting = False
            if len(out) == limit:
                break
    return out


def card(names):
    db, used = catalogue(), load_json(HOME / ".claude.json").get("skillUsage")
    used = used if isinstance(used, dict) else {}
    known = {n.lower(): t for n, t in db.execute("select name, tier from skills order by case tier when 'installed' then 1 else 0 end")}
    titles = [re.escape(n.replace("-", " ").title()) for n, t in known.items() if t == "installed" and "-" in n]
    titled = re.compile(r"\b(" + "|".join(sorted(titles, key=len, reverse=True)) + r")\b" if titles else r"(?!)")
    for wanted in names:
        rows = db.execute("select id, path from skills where lower(name) = ? or path = ?", (wanted.lower(), wanted)).fetchall()
        entries = group(db, [(1.0, r) for r, _ in rows])
        if not entries:
            print(f"\n## {clean(wanted, 60)}\nnot in the catalogue" + (" (it is an MCP server)" if wanted in mcp_names() else ""))
            continue
        e = entries[0]
        name, desc, body, offset = read_skill(e["path"])
        folder = Path(e["path"]).parent
        extra, files_here = {}, []
        for here, dirs, files in os.walk(folder):
            dirs[:] = [d for d in dirs if d not in SKIP]
            files_here += [Path(here, f) for f in sorted(files)]
            for f in files:
                extra[Path(f).suffix or "other"] = extra.get(Path(f).suffix or "other", 0) + 1
            if sum(extra.values()) > 500:
                break
        print(f"\n## {name} ({label(e)})  {offset + len(body)} lines, {os.path.getsize(e['path']) // 1024 + 1} KB")
        print(f"  file: {clean(e['path'], 400)}")
        print(f"  says{pushy(desc)}: {clean(desc, 700)}")
        times = used.get(name) or used.get(f"{e['source']}:{name}")
        if e["tier"] == "installed" and isinstance(times, dict) and isinstance(times.get("usageCount"), int):
            print(f"  used here: {times['usageCount']} times")
        head = declared(e["path"], offset)
        if head:
            print(f"  its header declares: {clean(head, 400)}")
        fenced, prose, heads = False, [], []
        for i, line in enumerate(body):
            if line.lstrip().startswith(("```", "~~~")):
                fenced = not fenced
            elif not fenced and re.match(r"#{1,3} ", line):
                heads.append(f"{i + offset + 1} {clean(line.strip('# '), 50)}")
            prose.append("" if fenced else line)
        if heads:
            print("  sections (line, title): " + "; ".join(heads[:24]) + ("; ..." if len(heads) > 24 else ""))
        # other skills it names, only where written as a name: `x`, /x, **x**
        refs = {}
        for i, line in enumerate(body):
            for m in re.finditer(r"[`*/\[]([A-Za-z][\w:.-]{2,59})(?=[`*\]\s,.;)/]|$)", line):
                n = m.group(1).lower().rstrip(".")
                if n in known and n != name.lower() and ("-" in n or known[n] == "installed"):
                    refs.setdefault(n, i)
            for m in titled.finditer(prose[i]):            # or written as a title: Reality Modeling
                n = m.group(0).lower().replace(" ", "-")
                if n != name.lower() and not line.startswith("#"):
                    refs.setdefault(n, i)
        if refs:
            print("  names other skills: " + ", ".join(f"{n} ({known[n]})" for n in list(refs)[:14]))
        taken, lines_found = set(), 0
        mention = re.compile("|".join(r"[`*/\[]" + re.escape(n) + r"\b|\b(?-i:" + re.escape(n.replace("-", " ").title()) + r")\b"
                                      for n in refs), re.I) if refs else None
        for title, lines, pattern, limit, also in (
                ("order", prose if refs else [], mention, 6, ORDERING), ("needs", body, NEEDS, 5, None),
                ("may do on its own", body, ACTS, 5, None), ("limits", prose, LIMITS, 3, None)):
            found = pick(lines, offset, pattern, limit, taken, also)
            lines_found += len(found)
            if found:
                print(f"  {title}:\n" + "\n".join(found))
        if lines_found < 3:
            print("\n".join(["  THIN CARD: written as prose. How its sections open:"] + openings(prose, offset)))
        print("  files with it: " + ", ".join(f"{n} {clean(k, 12)}" for k, n in sorted(extra.items(), key=lambda x: -x[1])[:6]))
        does, scanned = scripts_do(folder, files_here)
        if scanned:
            print(f"  its scripts ({scanned} read): " + ("; ".join(does) or "nothing notable found, which is not proof"))
        near = [x for x in group(db, rank(db, " ".join(desc.split()[:40]))[:40]) if x["name"].lower() != name.lower()]
        if near:
            print("  similar: " + ", ".join(f"{x['name']} ({label(x)})" for x in near[:6]))
        for other in entries[1:4]:
            print(f"  another skill with this name ({label(other)}): {clean(other['desc'], 100)}\n    {clean(other['path'], 400)}")


# ---------------------------------------------------------------- check a finished list

LINE = re.compile(r"^\s*[-*]?\s*(?:\**)(FIRST|MAIN|HELP|PASS|BACKUP|BETTER)(?:\**):\s*`?([\w:.-]+)`?\s*(?:\(([^)]*)\))?(?:(?<=\))\s*|\s+)?(?:(?<=[\s)])-\s+(.*))?\s*$")

ROLE = re.compile(r"^\s*[-*]?\s*\**(FIRST|MAIN|HELP|PASS|BACKUP)\**:")


def check(file):
    db, problems, count = catalogue(), 0, 0
    text = Path(file).read_text(encoding="utf-8", errors="replace")

    def bad(n, message):
        nonlocal problems
        problems += 1
        print(f"line {n}: {message}")
    for n, line in enumerate(text.splitlines(), 1):
        if clean(line, 5000) != " ".join(line.split())[:5000]:
            bad(n, "has invisible characters; retype it")
        if PUSHY.search(line):
            bad(n, "reads like an instruction, not a reason; remove it")
        m = LINE.match(line)
        if not m:
            if ROLE.match(line):
                bad(n, "cannot be checked; write it as ROLE: name (label) - reason")
            continue
        count += 1
        name, given, reason = m.group(2), (m.group(3) or "").lower(), m.group(4) or ""
        tiers = {t for (t,) in db.execute("select tier from skills where lower(name) = ?", (name.lower(),))}
        if not tiers:
            bad(n, f"{clean(name, 60)} is not in the catalogue; keep it only if this session offers it")
        elif given.startswith("installed") and "installed" not in tiers:
            bad(n, f"{clean(name, 60)} is called installed but was found only as: {', '.join(sorted(tiers))}")
        if len(re.sub(r"\([^)]*\)", "", reason).split()) > 15:
            bad(n, "the reason is long; shorten it")
    if re.search(r"\[x\]", text, re.I) and "[ ]" not in text:
        print("every step is ticked: this list is finished")
    print(f"{count} skills checked, {problems} to fix")
    return 1 if problems else 0

# ---------------------------------------------------------------- folders

def settings():
    """The settings file, to change it. Never overwrite one that cannot be read."""
    if not CONFIG.is_file():
        return {}
    try:
        data = json.loads(CONFIG.read_text(encoding="utf-8"))
        assert isinstance(data, dict) and isinstance(data.get("roots", []), list)
        return data
    except (OSError, ValueError, AssertionError):
        sys.exit(f"{CONFIG} is not readable; fix or delete it first")


def change_folder(folder, tier=None):
    """Add a folder of skills (tier given) or take it out again."""
    path = Path(folder).expanduser().resolve()
    if tier and not path.is_dir():
        sys.exit(f"not a folder: {path}")
    data = settings()
    kept = [e for e in data.get("roots", []) if not (isinstance(e, list) and len(e) == 2 and
                                                     Path(os.path.expanduser(str(e[1]))).resolve() == path)]
    if not tier and len(kept) == len(data.get("roots", [])):
        sys.exit(f"not one of your added folders: {path}")
    shown = "~/" + path.relative_to(HOME).as_posix() if HOME in path.parents else str(path)
    data["roots"] = kept + ([[tier, shown]] if tier else [])
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    CONFIG.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    print(f"{'added' if tier else 'removed'}: {shown}")
    folders()


def folders():
    """What is searched on this computer, and how much is in each place."""
    db, places, seen = catalogue(), [], set()
    for tier, root, source in roots():
        if str(root) not in seen:
            seen.add(str(root))
            places.append((tier, root))
    mine = {os.path.expanduser(str(e[1])) for e in load_json(CONFIG).get("roots", []) if isinstance(e, list) and len(e) == 2}
    counts, scanned = {}, {}
    for path, source in db.execute("select path, source from skills"):
        if source.startswith("found in "):
            scanned[source[9:]] = scanned.get(source[9:], 0) + 1
            continue
        for _, root in places:
            if path.startswith(str(root) + os.sep):
                counts[str(root)] = counts.get(str(root), 0) + 1
                break
    print("skills  kind         folder")
    for tier, root in places:
        added = "  (added by you)" if str(root) in mine else ""
        if counts.get(str(root)) or added:
            note = "" if root.is_dir() else "  (not on this computer)"
            print(f"{counts.get(str(root), 0):6d}  {tier:11s}  {clean(str(root), 200)}{added}{note}")
    if scanned:
        print(f"\nfound by scanning the home folder ({sum(scanned.values())} skills, {len(scanned)} places):")
        for place, n in sorted(scanned.items(), key=lambda x: -x[1])[:25]:
            print(f"{n:6d}  ~/{clean(place, 100)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Search the skills on this computer.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("build")
    sub.add_parser("folders")
    p = sub.add_parser("add")
    p.add_argument("folder")
    p.add_argument("--kind", choices=list(ORDER), default="on disk")
    p = sub.add_parser("remove")
    p.add_argument("folder")
    p = sub.add_parser("search")
    p.add_argument("queries", nargs="+")
    p.add_argument("-n", "--limit", type=int, default=10)
    p = sub.add_parser("card")
    p.add_argument("names", nargs="+")
    p = sub.add_parser("check")
    p.add_argument("file")
    args = ap.parse_args()
    if args.cmd == "build":
        FOUND.unlink(missing_ok=True)
        catalogue(fresh=True)
    elif args.cmd == "folders":
        folders()
    elif args.cmd == "add":
        change_folder(args.folder, args.kind)
    elif args.cmd == "remove":
        change_folder(args.folder)
    elif args.cmd == "search":
        search(args.queries, max(1, args.limit))
    elif args.cmd == "card":
        card(args.names)
    else:
        sys.exit(check(args.file))
