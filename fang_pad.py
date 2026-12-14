"""fang_pad - KraitPy's mobile-friendly editor and 2-step line fixer.

Part 2 of 4. Used by krait.py through two functions:
    edit(ui, path)   -> opens the editor, returns "run" or None
    check(ui, path)  -> inspects the last 10 lines, fixes only on request

Nothing you type is ever auto-corrected.
"""
import builtins
try:
    import curses
    _KEY_ENTER = _KEY_ENTER
    _KEY_BACKSPACE = _KEY_BACKSPACE
except ImportError:
    curses = None
    _KEY_ENTER = 10
    _KEY_BACKSPACE = 127
import keyword
import os
import re

WINDOW = 10
SYMBOLS = ["Tab", "()", "[]", '""', ":", "="]
ENTER_KEYS = ("\n", "\r", _KEY_ENTER)
BACK_KEYS = ("\x7f", "\b", _KEY_BACKSPACE)
WORD = re.compile(r"\b[A-Za-z_]\w*")
PAIRS = {"(": ")", "[": "]", "{": "}"}
BLOCKS = ("if", "elif", "else", "for", "while", "def", "class",
          "try", "except", "finally", "with")
COMMON = ["print", "input", "range", "len", "int", "str", "float", "list",
          "dict", "set", "sum", "min", "max", "type", "bool", "round",
          "sorted", "enumerate", "open", "tuple", "abs", "zip", *keyword.kwlist]
METHODS = ["append", "remove", "insert", "upper", "lower", "split", "strip",
           "replace", "format", "items", "values", "count", "index", "title"]


def mask(lines):
    """Blank out strings and comments so only real code is inspected.

    Returns one (code, open_quote, comment_start) tuple per line.
    """
    result, triple = [], None
    for line in lines:
        code, quote, comment, i = list(line), triple, len(line), 0
        while i < len(line):
            if quote:
                if line[i] == "\\":
                    code[i:i + 2] = " " * len(code[i:i + 2])
                    i += 2
                elif line.startswith(quote, i):
                    i += len(quote)
                    quote = None
                else:
                    code[i] = " "
                    i += 1
            elif line[i] == "#":
                comment = i
                del code[i:]
                break
            elif line[i] in "\"'":
                quote = line[i] * 3 if line.startswith(line[i] * 3, i) else line[i]
                i += len(quote)
            else:
                i += 1
        triple = quote if quote and len(quote) == 3 else None
        result.append(("".join(code), quote, comment))
    return result


def distance(a, b):
    """Edit distance where swapping two neighbouring letters counts as one."""
    rows = [list(range(len(b) + 1))]
    for i, left in enumerate(a, 1):
        row = [i]
        for j, right in enumerate(b, 1):
            cost = min(rows[-1][j] + 1, row[-1] + 1,
                       rows[-1][j - 1] + (left != right))
            if i > 1 and j > 1 and left == b[j - 2] and a[i - 2] == right:
                cost = min(cost, rows[-2][j - 2] + 1)
            row.append(cost)
        rows.append(row)
    return rows[-1][-1]


def defined_names(codes):
    """Collect the names the script creates for itself."""
    names = set()
    patterns = (
        r"^\s*(?:def|class)\s+(\w+)",
        r"^\s*(?:async\s+)?def\s+\w+\s*\((.*)\)",
        r"^\s*((?:\w+\s*,\s*)*\w+)\s*(?::[^=]+)?(?:[-+*/%]|//|\*\*)?=(?!=)",
        r"\bfor\s+(.+?)\s+in\b",
        r"^\s*(?:from\s+\S+\s+)?import\s+(.+)",
        r"\bas\s+(\w+)",
        r"\blambda\s+([^:]+):",
        r"(\w+)\s*:=",
    )
    for code in codes:
        for pattern in patterns:
            for found in re.findall(pattern, code):
                names.update(WORD.findall(found))
    return names


def suggest(word, names, attribute):
    """Return the most likely intended word, or None."""
    if word in names or word in keyword.kwlist or hasattr(builtins, word):
        return None
    if len(word) < 3 or word in METHODS:
        return None
    if attribute:
        near = [m for m in METHODS if len(word) >= 5 and distance(word, m) == 1]
        return near[0] if near else None
    pool = sorted(n for n in names if len(n) >= 3) + COMMON
    for option in pool:
        if option.lower() == word.lower():
            return option
    for option in pool:
        if distance(word, option) != 1:
            continue
        # Three-letter words are only fixed for swaps or a missing last letter.
        if len(word) > 3 or sorted(word) == sorted(option) or option[:-1] == word:
            return option
    if len(word) >= 7:
        return next((o for o in pool if distance(word, o) == 2), None)
    return None


def fix_words(lines, start, issues):
    """Step 1: repair misspelled keywords, built-ins and variable names."""
    masked = mask(lines)
    codes = [item[0] for item in masked]
    if any("import *" in code for code in codes):
        return
    names = defined_names(codes)
    for number in range(start, len(lines)):
        for match in reversed(list(WORD.finditer(codes[number]))):
            word, left, right = match.group(), match.start(), match.end()
            attribute = codes[number][:left].endswith(".")
            better = suggest(word, names, attribute)
            if better:
                line = lines[number]
                lines[number] = line[:left] + better + line[right:]
                issues.append((number, f"'{word}' looks like '{better}'"))


def close_quotes(lines, start, issues):
    """Step 2: close any string left open."""
    for number in range(start, len(lines)):
        quote = mask(lines)[number][1]
        if not quote:
            continue
        if len(quote) == 3:
            if number == len(lines) - 1:
                lines[number] += quote
                issues.append((number, "triple quote is never closed"))
            continue
        body = lines[number].rstrip()
        cut = len(body.rstrip(")]}:"))
        lines[number] = body[:cut] + quote + body[cut:]
        issues.append((number, f"missing closing {quote}"))


def new_statement(line, indent):
    """True if a line clearly starts fresh code rather than continuing."""
    text = line.lstrip()
    if len(line) - len(text) > indent:
        return False
    return bool(re.match(r"(\w+\s*=[^=]|\w+\(|(if|for|while|def|class)\b)", text))


def fix_brackets(lines, start, issues):
    """Step 3: repair extra, mismatched or unclosed brackets."""
    stack = []
    for number in range(len(lines)):
        code = mask(lines)[number][0]
        changed = list(lines[number])
        for index, char in enumerate(code):
            if char in PAIRS:
                stack.append((PAIRS[char], number))
            elif char in PAIRS.values():
                expected = stack.pop()[0] if stack else ""
                if expected != char and number >= start:
                    changed[index] = expected
                    issues.append((number, f"'{char}' does not match"))
        lines[number] = "".join(changed)
        if not stack or number < start:
            continue
        opened = lines[stack[0][1]]
        indent = len(opened) - len(opened.lstrip())
        rest = [row for row in lines[number + 1:] if row.strip()]
        if rest and not new_statement(rest[0], indent):
            continue
        closers = "".join(item[0] for item in reversed(stack))
        code, _, comment = mask(lines)[number]
        end = len(lines[number][:comment].rstrip())
        if code.rstrip().endswith(":"):
            end = len(code.rstrip()) - 1
        lines[number] = lines[number][:end] + closers + lines[number][end:]
        issues.append((number, f"missing {closers}"))
        stack = []


def fix_blocks(lines, start, issues):
    """Step 4: repair block lines such as a missing colon."""
    depth = 0
    for number, (code, _, comment) in enumerate(mask(lines)):
        inside = depth
        depth += sum(code.count(c) for c in PAIRS)
        depth -= sum(code.count(c) for c in PAIRS.values())
        words = WORD.findall(code)
        if number < start or inside or depth or not words:
            continue
        if not code.lstrip().startswith(words[0]) or words[0] not in BLOCKS:
            continue
        line = lines[number]
        body, tail = line[:comment].rstrip(), line[comment:]
        if words[:2] == ["else", "if"]:
            body = body.replace("else if", "elif", 1)
            issues.append((number, "'else if' should be 'elif'"))
        if words[0] in ("if", "elif", "while"):
            body, count = re.subn(r"^([^(\[{]*[\w\])\s])(?<![=!<>:+\-*/])=(?!=)",
                                  r"\1==", body)
            if count:
                issues.append((number, "use '==' to compare"))
        bare = re.sub(r"\([^()]*\)|\[[^\[\]]*\]|\{[^{}]*\}", "", mask([body])[0][0])
        if ":" not in bare and not body.endswith("\\"):
            if words[0] == "def" and "(" not in body:
                body += "()"
            body += ":"
            issues.append((number, "missing ':' at the end"))
        lines[number] = body + ("  " + tail if tail else "")


def inspect(lines):
    """Check the last 10 lines. Returns (fixed_lines, issues)."""
    fixed, issues = list(lines), []
    end = len(fixed)
    while end and not fixed[end - 1].strip():
        end -= 1
    work, start = fixed[:end], max(0, end - WINDOW)
    for step in (fix_words, close_quotes, fix_brackets, fix_blocks):
        step(work, start, issues)
    return work + fixed[end:], sorted(issues)


def inspection_popup(ui, lines):
    """Show findings. Return fixed lines only if Fix Now is pressed."""
    fixed, issues = inspect(lines)
    if not issues:
        ui.popup("Inspection", "The last 10 lines look good.")
        return None
    pages = [issues[i:i + 4] for i in range(0, len(issues), 4)]
    page = 0
    while True:
        body = "\n".join(f"Line {n + 1}: {text}" for n, text in pages[page])
        buttons = ["Fix Now", "Dismiss"]
        if len(pages) > 1:
            body += f"\n\nPage {page + 1} of {len(pages)}"
            buttons.append("More")
        choice = ui.popup("Inspection", body, tuple(buttons))
        if choice == 0:
            return fixed
        if choice == 1:
            return None
        page = (page + 1) % len(pages)


def read_lines(path):
    with open(path, encoding="utf-8", errors="replace") as handle:
        return handle.read().expandtabs(4).split("\n")


def write_lines(path, lines):
    with open(path + ".tmp", "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines))
    os.replace(path + ".tmp", path)


class Editor:
    """Full-screen editor with a symbol bar and action pills."""

    def __init__(self, ui, path):
        self.ui, self.path = ui, path
        self.lines = read_lines(path)
        self.row = self.col = self.top = self.shift = 0
        self.zone, self.pick = "text", 0
        self.dirty, self.before_fix = False, None

    def actions(self):
        undo = ["Undo Fix"] if self.before_fix else []
        return ["Check Code", "Run", "Save", *undo, "Back"]

    def draw(self):
        ui = self.ui
        height, width = ui.size()
        symbol_rows = len(ui.pill_rows(SYMBOLS, width - 1))
        action_rows = len(ui.pill_rows(self.actions(), width - 1))
        self.room = max(1, height - symbol_rows - action_rows - 2)
        self.top = max(min(self.top, self.row), self.row - self.room + 1)
        self.shift = max(0, self.col - (width - 9))
        ui.screen.erase()
        mark = " •" if self.dirty else ""
        ui.text(0, 1, os.path.basename(self.path) + mark, ui.accent | curses.A_BOLD)
        for y, line in enumerate(self.lines[self.top:self.top + self.room], 1):
            number = self.top + y - 1
            ui.text(y, 0, f"{number + 1:>3} ", ui.muted)
            ui.text(y, 5, line[self.shift:])
            if number == self.row and self.zone == "text":
                under = line[self.col:self.col + 1] or " "
                ui.text(y, 5 + self.col - self.shift, under, curses.A_REVERSE)
        ui.hits = []
        ui.pills(height - action_rows - symbol_rows, 0, width - 1, SYMBOLS,
                 self.pick if self.zone == "symbols" else None)
        ui.hits = [(y, a, b, i + 100) for y, a, b, i in ui.hits]
        ui.pills(height - action_rows, 0, width - 1, self.actions(),
                 self.pick if self.zone == "actions" else None)
        ui.screen.refresh()

    def insert(self, text, back=0):
        line = self.lines[self.row]
        self.lines[self.row] = line[:self.col] + text + line[self.col:]
        self.col += len(text) - back
        self.dirty, self.before_fix = True, None

    def newline(self):
        line = self.lines[self.row]
        head, tail = line[:self.col], line[self.col:]
        indent = len(head) - len(head.lstrip(" "))
        code = mask([head])[0][0].strip()
        if code.endswith((":", "(", "[", "{")):
            indent += 4
        elif re.match(r"(return|pass|break|continue|raise)\b", code):
            indent = max(0, indent - 4)
        self.lines[self.row:self.row + 1] = [head, " " * indent + tail.lstrip()]
        self.row, self.col = self.row + 1, indent
        self.dirty, self.before_fix = True, None

    def backspace(self):
        line = self.lines[self.row]
        if self.col:
            # Inside leading spaces, step back one indent level at a time.
            step = 1
            if not line[:self.col].strip():
                step = (self.col - 1) % 4 + 1
            self.lines[self.row] = line[:self.col - step] + line[self.col:]
            self.col -= step
        elif self.row:
            self.row -= 1
            self.col = len(self.lines[self.row])
            self.lines[self.row] += self.lines.pop(self.row + 1)
        else:
            return
        self.dirty, self.before_fix = True, None

    def symbol(self, index):
        name = SYMBOLS[index]
        if name == "Tab":
            self.insert("    ")
        else:
            self.insert(name, back=1 if len(name) == 2 else 0)
        self.zone = "text"

    def action(self, name):
        """Run an action pill. Returns True when the editor should close."""
        if name == "Check Code":
            fixed = inspection_popup(self.ui, self.lines)
            if fixed:
                self.before_fix, self.lines = self.lines, fixed
                self.dirty = True
        elif name == "Undo Fix":
            self.lines, self.before_fix = self.before_fix, None
            self.zone, self.dirty = "text", True
        elif name in ("Save", "Run"):
            write_lines(self.path, self.lines)
            self.dirty = False
            return name == "Run"
        else:
            answer = 1
            if self.dirty:
                answer = self.ui.popup("Unsaved changes", "Save before leaving?",
                                       ("Save", "Discard", "Stay"))
            if answer == 0:
                write_lines(self.path, self.lines)
            return answer != 2
        return False

    def move(self, key):
        """Arrow-key movement across text, symbol bar and actions."""
        if self.zone != "text":
            count = len(SYMBOLS if self.zone == "symbols" else self.actions())
            if key in (curses.KEY_LEFT, curses.KEY_RIGHT):
                step = 1 if key == curses.KEY_RIGHT else -1
                self.pick = (self.pick + step) % count
            elif key == curses.KEY_UP:
                self.zone = "text" if self.zone == "symbols" else "symbols"
                self.pick = 0
            elif key == curses.KEY_DOWN:
                self.zone, self.pick = "actions", 0
        elif key == curses.KEY_UP:
            self.row = max(0, self.row - 1)
        elif key == curses.KEY_DOWN:
            if self.row == len(self.lines) - 1:
                self.zone, self.pick = "symbols", 0
            else:
                self.row += 1
        elif key == curses.KEY_LEFT:
            self.col = max(0, self.col - 1)
        else:
            self.col += 1

    def run(self):
        arrows = (curses.KEY_UP, curses.KEY_DOWN, curses.KEY_LEFT, curses.KEY_RIGHT)
        while True:
            self.draw()
            key = self.ui.key()
            choice = self.ui.tapped(key)
            if choice is None and key in ENTER_KEYS and self.zone != "text":
                choice = self.pick + (100 if self.zone == "symbols" else 0)
            if choice is not None:
                if choice >= 100:
                    self.symbol(choice - 100)
                else:
                    name = self.actions()[choice]
                    if self.action(name):
                        return "run" if name == "Run" else None
            elif isinstance(key, tuple):
                if 1 <= key[1] <= self.room:
                    self.row = min(len(self.lines) - 1, self.top + key[1] - 1)
                    self.col, self.zone = max(0, key[2] - 5 + self.shift), "text"
            elif key in arrows:
                self.move(key)
            elif key in ENTER_KEYS:
                self.newline()
            elif key in BACK_KEYS:
                self.backspace()
                self.zone = "text"
            elif isinstance(key, str) and (key == "\t" or key.isprintable()):
                self.zone = "text"
                self.insert("    " if key == "\t" else key)
            self.col = min(self.col, len(self.lines[self.row]))


def edit(ui, path):
    """Entry point used by krait.py."""
    return Editor(ui, path).run()


def check(ui, path):
    """Inspect a saved file from the home screen."""
    fixed = inspection_popup(ui, read_lines(path))
    if fixed:
        write_lines(path, fixed)
