"""pit_forge - KraitPy's extension loader and SQLite / HTTP Mini-Studio.

Part 4 of 4.
    load_chapters(core)      -> core chapters plus any from chapters_ext.py
    open_studio(ui, state)   -> opens the Mini-Studio

ADDING CHAPTERS
Create chapters_ext.py next to krait.py using this exact shape:

    CHAPTERS = [
        {
            "title": "Working with Text",
            "turns": [
                # (heading, explanation, example code)
                ("Shouting", "upper() makes capitals.",
                 'print("hi".upper())'),
                ("Length", "len() counts characters.",
                 'print(len("snake"))'),
            ],
            "task": {
                "prompt": ['Print "krait" in capitals.'],
                "hint": "Call .upper() on the string.",
                "solution": 'print("krait".upper())',
                "needs": ["Call"],   # optional ast node names
            },
        },
    ]

The expected output is whatever "solution" prints. Keep your chapter order
stable, because progress is remembered by position. Only add extension files
you trust: they are ordinary Python and run on your phone.
"""
try:
    import curses
    _KEY_ENTER = _KEY_ENTER
    _KEY_BACKSPACE = _KEY_BACKSPACE
except ImportError:
    curses = None
    _KEY_ENTER = 10
    _KEY_BACKSPACE = 127
import json
import os
import runpy
import sqlite3
import textwrap
import time
import urllib.error
import urllib.request
from pathlib import Path

from venom_path import choose, screen

APP_DIR = os.path.dirname(os.path.abspath(__file__))
SCRIPT_DIR = os.path.join(APP_DIR, "scripts")
EXT_FILE = os.path.join(APP_DIR, "chapters_ext.py")
SAMPLE_DB = os.path.join(SCRIPT_DIR, "sample.db")
ENTER_KEYS = ("\n", "\r", _KEY_ENTER)
BACK_KEYS = ("\x7f", "\b", _KEY_BACKSPACE)
MAX_ROWS = 50
MAX_BYTES = 20000
PROBLEMS = []


def clean(value, limit=None):
    """Make any value safe to draw on the terminal."""
    text = str(value).replace("\r", "").replace("\t", "    ")
    text = "".join(c if c.isprintable() or c == "\n" else "?" for c in text)
    if limit and len(text) > limit:
        return text[:limit - 1] + "…"
    return text


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate(chapter):
    """Check one extension chapter and return a safe copy of it."""
    require(isinstance(chapter, dict), "a chapter must be a dictionary")
    title, turns, task = (chapter.get(k) for k in ("title", "turns", "task"))
    require(isinstance(title, str) and title.strip(), "missing title")
    require(isinstance(turns, (list, tuple)) and turns, "missing turns")
    for turn in turns:
        require(isinstance(turn, (list, tuple)) and len(turn) == 3
                and all(isinstance(part, str) for part in turn),
                "each turn needs heading, explanation and example")
    require(isinstance(task, dict), "missing task")
    for key in ("hint", "solution"):
        require(isinstance(task.get(key), str), f"task needs a text '{key}'")
    prompt = task.get("prompt")
    require(isinstance(prompt, (list, tuple))
            and all(isinstance(line, str) for line in prompt),
            "task 'prompt' must be a list of lines")
    needs = task.get("needs", [])
    require(isinstance(needs, (list, tuple))
            and all(isinstance(need, str) for need in needs),
            "task 'needs' must be a list of names")
    compile(task["solution"], "<solution>", "exec")
    return {"title": title, "turns": list(turns),
            "task": {**task, "needs": list(needs)}}


def load_chapters(core):
    """Merge core chapters with valid ones from chapters_ext.py."""
    PROBLEMS.clear()
    chapters = list(core)
    if not os.path.isfile(EXT_FILE):
        return chapters
    try:
        extras = runpy.run_path(EXT_FILE).get("CHAPTERS")
        require(isinstance(extras, list), "CHAPTERS list not found")
    except Exception as err:
        PROBLEMS.append(f"chapters_ext.py: {type(err).__name__}: {err}")
        return chapters
    for number, extra in enumerate(extras, 1):
        try:
            chapters.append(validate(extra))
        except (ValueError, SyntaxError) as err:
            PROBLEMS.append(f"Extra chapter {number} skipped: {err}")
    return chapters


def ask(ui, title, value=""):
    """Free-text input box. Returns None when cancelled."""
    while True:
        height, width = ui.size()
        wide = max(20, width - 2)
        lines = textwrap.wrap(value + "▏", wide - 4,
                              drop_whitespace=False) or ["▏"]
        lines = lines[-max(1, height - 7):]
        ui.screen.erase()
        ui.box(0, 0, len(lines) + 4, wide, title)
        for y, line in enumerate(lines, 2):
            ui.text(y, 2, line)
        ui.hits = []
        ui.pills(len(lines) + 4, 0, width - 1, ["OK", "Cancel"], None)
        ui.screen.refresh()
        key = ui.key()
        choice = ui.tapped(key)
        if choice == 1:
            return None
        if choice == 0 or key in ENTER_KEYS:
            return value.strip()
        if key in BACK_KEYS:
            value = value[:-1]
        elif isinstance(key, str) and key.isprintable():
            value += key


def find_databases():
    found = []
    for folder in (SCRIPT_DIR, APP_DIR):
        if os.path.isdir(folder):
            found += [os.path.join(folder, name)
                      for name in sorted(os.listdir(folder))
                      if name.lower().endswith((".db", ".sqlite", ".sqlite3"))]
    return found


def make_sample():
    """Create a small practice database."""
    os.makedirs(SCRIPT_DIR, exist_ok=True)
    link = sqlite3.connect(SAMPLE_DB)
    try:
        with link:
            link.execute("CREATE TABLE IF NOT EXISTS students"
                         "(id INTEGER PRIMARY KEY, name TEXT, marks INTEGER)")
            link.executemany(
                "INSERT OR IGNORE INTO students VALUES (?, ?, ?)",
                [(1, "Asha", 82), (2, "Ravi", 67), (3, "Meera", 91)])
    finally:
        link.close()


def query(path, sql, writable=False):
    """Run one SQL statement. Returns (column_names, rows, changed)."""
    mode = "rw" if writable else "ro"
    link = sqlite3.connect(f"{Path(path).as_uri()}?mode={mode}", uri=True)
    deadline = time.monotonic() + 5
    link.set_progress_handler(lambda: time.monotonic() > deadline, 1000)
    try:
        with link:
            cursor = link.execute(sql)
            names = [c[0] for c in cursor.description or []]
            rows = cursor.fetchmany(MAX_ROWS) if names else []
        return names, rows, link.total_changes
    finally:
        link.close()


def format_rows(names, rows):
    """Show rows as stacked cards, which fit narrow screens."""
    if not rows:
        return "No rows. Columns: " + ", ".join(names)
    cards = []
    for number, row in enumerate(rows, 1):
        fields = [f"  {clean(n)}: {clean(v, 80)}" for n, v in zip(names, row)]
        cards.append(f"Row {number}\n" + "\n".join(fields))
    if len(rows) == MAX_ROWS:
        cards.append(f"Showing the first {MAX_ROWS} rows.")
    return "\n\n".join(cards)


def run_sql(ui, path, sql):
    """Run typed SQL, asking before anything that changes data."""
    try:
        try:
            names, rows, changed = query(path, sql)
        except sqlite3.OperationalError as err:
            if "readonly" not in str(err):
                raise
            if ui.popup("Change data?", "This will modify the database.",
                        ("Cancel", "Apply")) != 1:
                return
            names, rows, changed = query(path, sql, writable=True)
    except (sqlite3.Error, sqlite3.Warning, ValueError) as err:
        ui.popup("SQL problem", clean(err))
        return
    result = format_rows(names, rows) if names else f"Done. Rows changed: {changed}"
    screen(ui, "Result", result, ("Back",))


def database_view(ui, path):
    """Browse tables, or type a query."""
    while True:
        try:
            tables = [row[0] for row in query(
                path, "SELECT name FROM sqlite_master WHERE type IN "
                      "('table', 'view') ORDER BY name")[1]]
        except sqlite3.Error as err:
            ui.popup("Can't open database", clean(err))
            return
        options = [f"▸ {clean(name)}" for name in tables]
        pick = choose(ui, os.path.basename(path), "Tap a table to look inside.",
                      options + ["Type SQL", "← Back"])
        if pick == len(tables) + 1:
            return
        if pick == len(tables):
            sql = ask(ui, "SQL query")
            if sql:
                run_sql(ui, path, sql)
        else:
            quoted = '"' + tables[pick].replace('"', '""') + '"'
            run_sql(ui, path, f"SELECT * FROM {quoted} LIMIT {MAX_ROWS}")


def sqlite_studio(ui):
    while True:
        paths = find_databases()
        options = [os.path.basename(p) for p in paths]
        pick = choose(ui, "SQLite", "Databases in your KraitPy folders.",
                      options + ["+ Practice database", "← Back"])
        if pick == len(paths) + 1:
            return
        if pick == len(paths):
            try:
                make_sample()
            except (sqlite3.Error, OSError) as err:
                ui.popup("Could not create", clean(err))
            else:
                database_view(ui, SAMPLE_DB)
        else:
            database_view(ui, paths[pick])


def send(url, body=None):
    """Send a GET, or a JSON POST when a body is given. Returns text."""
    require(url.lower().startswith(("http://", "https://")),
            "The address must start with http:// or https://")
    headers = {"User-Agent": "KraitPy"}
    if body is not None:
        json.loads(body)
        headers["Content-Type"] = "application/json"
        body = body.encode("utf-8")
    request = urllib.request.Request(url, data=body, headers=headers)
    started = time.perf_counter()
    try:
        reply = urllib.request.urlopen(request, timeout=10)
    except urllib.error.HTTPError as err:
        reply = err
    with reply:
        status = reply.getcode()
        raw = reply.read(MAX_BYTES + 1)
    elapsed = time.perf_counter() - started
    text = raw[:MAX_BYTES].decode("utf-8", errors="replace")
    try:
        text = json.dumps(json.loads(text), indent=2, ensure_ascii=False)
    except ValueError:
        text = text.strip()
    note = "\n\n(Reply was long, so it is cut here.)" if len(raw) > MAX_BYTES else ""
    return f"Status {status} · {elapsed:.2f}s\n\n{text}{note}"


def http_studio(ui):
    url = "https://"
    while True:
        pick = choose(ui, "HTTP tester", "GET reads data. POST sends JSON.",
                      ["GET request", "POST request", "← Back"])
        if pick == 2:
            return
        typed = ask(ui, "Web address", url)
        if not typed:
            continue
        url = typed
        body = None
        if pick == 1:
            body = ask(ui, "JSON body", '{"name": "krait"}')
            if body is None:
                continue
        ui.popup("Ready", "Tap Send. It may take a few seconds.", ("Send",))
        try:
            result = send(url, body)
        except json.JSONDecodeError:
            ui.popup("Check the body", "That is not valid JSON.")
            continue
        except urllib.error.URLError as err:
            ui.popup("Could not connect", clean(f"Check your internet and the "
                                                f"address.\n{err.reason}"))
            continue
        except Exception as err:
            ui.popup("Request failed", clean(err))
            continue
        if screen(ui, "Response", clean(result), ("Back", "Save")) == 1:
            save_response(ui, result)


def save_response(ui, result):
    """Keep the latest response in the scripts folder."""
    try:
        os.makedirs(SCRIPT_DIR, exist_ok=True)
        with open(os.path.join(SCRIPT_DIR, "response.txt"), "w",
                  encoding="utf-8") as handle:
            handle.write(result)
    except OSError as err:
        ui.popup("Could not save", clean(err))
    else:
        ui.popup("Saved", "Saved as scripts/response.txt")


def extension_status(ui):
    from venom_path import CHAPTERS
    total = len(load_chapters(CHAPTERS))
    lines = [f"Extra chapters loaded: {total - len(CHAPTERS)}"]
    if not os.path.isfile(EXT_FILE):
        lines.append("Add chapters_ext.py to the KraitPy folder to get more.")
    lines += PROBLEMS
    screen(ui, "Extensions", clean("\n\n".join(lines)), ("Back",))


def open_studio(ui, state):
    """Entry point used by krait.py."""
    tools = (sqlite_studio, http_studio, extension_status)
    while True:
        pick = choose(ui, "Mini-Studio", "Small tools, nothing to install.",
                      ["SQLite explorer", "HTTP tester", "Extensions", "← Back"])
        if pick == len(tools):
            return
        tools[pick](ui)
