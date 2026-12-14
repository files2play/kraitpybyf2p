#!/usr/bin/env python3
"""KraitPy by files2play - a calm, mobile-friendly Python runner for Termux.

Part 1 of 4: startup pop-up, mode memory, navigation and the fast runner.

Hooks used by the other parts (each is picked up automatically if present):
    fang_pad.edit(ui, path)                -> returns "run" or None
    fang_pad.check(ui, path)               -> shows the inspection pop-up
    venom_path.start(ui, state, save)      -> opens the learning journey
    pit_forge.open_studio(ui, state)       -> opens the mini-studio
"""
try:
    import curses
    _KEY_ENTER = _KEY_ENTER
    _KEY_BACKSPACE = _KEY_BACKSPACE
except ImportError:
    curses = None
    _KEY_ENTER = 10
    _KEY_BACKSPACE = 127
import importlib
import json
import locale
import os
import subprocess
import sys
import tempfile
import textwrap
import time

APP_DIR = os.path.dirname(os.path.abspath(__file__))
STATE_FILE = os.path.join(APP_DIR, ".kraitpy_state.json")
SCRIPT_DIR = os.path.join(APP_DIR, "scripts")
NAV = ["Check", "Run", "Modes", "Exit"]
MODES = {"runner": "Runner Mode", "learner": "Learner Mode"}
ENTER_KEYS = ("\n", "\r", _KEY_ENTER)
BACK_KEYS = ("\x7f", "\b", _KEY_BACKSPACE)

# Runs the user's script in a child process and saves a small error report,
# so input() prompts stay visible and no raw traceback reaches the screen.
RUNNER = r"""
import json, os, runpy, sys, traceback
report, script = sys.argv[1], sys.argv[2]
sys.argv = [script]
sys.path[0] = os.path.dirname(script)
try:
    runpy.run_path(script, run_name="__main__")
except SystemExit:
    raise
except BaseException as err:
    lines = [f.lineno for f in traceback.extract_tb(err.__traceback__)
             if f.filename == script]
    line = lines[-1] if lines else None
    message = str(err)
    if isinstance(err, SyntaxError) and err.filename == script:
        line, message = err.lineno, err.msg
    with open(report, "w", encoding="utf-8") as handle:
        json.dump({"type": type(err).__name__, "msg": message,
                   "line": line}, handle)
    sys.exit(1)
"""

EXPLAIN = {
    "SyntaxError": "Python could not read this line. Look for a missing colon, quote or bracket.",
    "IndentationError": "The spaces at the start of this line don't match the lines around it.",
    "TabError": "Tabs and spaces are mixed. Use spaces only.",
    "NameError": "You used a name Python doesn't know yet. Check the spelling, or create it first.",
    "TypeError": "Two kinds of data don't work together here, such as text plus a number.",
    "ValueError": "The value has the right type but can't be used, such as int('hello').",
    "ZeroDivisionError": "A number can't be divided by zero.",
    "IndexError": "You asked for a list position that doesn't exist. Counting starts at 0.",
    "KeyError": "That key is not in the dictionary.",
    "AttributeError": "This object doesn't have the feature you asked for.",
    "ModuleNotFoundError": "That module isn't installed. Check the name, or install it with pip.",
    "FileNotFoundError": "The file could not be found. Check its name and folder.",
    "RecursionError": "A function kept calling itself without stopping.",
    "KeyboardInterrupt": "You stopped the program.",
    "EOFError": "The program expected more input.",
}


def load_state():
    """Return saved state, or fresh defaults if missing or damaged."""
    state = {"mode": None, "progress": {}, "last_file": None}
    try:
        with open(STATE_FILE, encoding="utf-8") as handle:
            saved = json.load(handle)
        if isinstance(saved, dict):
            state.update(saved)
    except (OSError, ValueError):
        return state
    return state


def write_text(path, text):
    """Write safely: a temporary file first, then swap it into place."""
    temp = path + ".tmp"
    with open(temp, "w", encoding="utf-8") as handle:
        handle.write(text)
    os.replace(temp, path)


def save_state(state):
    write_text(STATE_FILE, json.dumps(state, indent=2))


class UI:
    """Small drawing and input toolkit shared by every screen."""

    def __init__(self, screen):
        self.screen = screen
        self.hits = []
        curses.curs_set(0)
        curses.use_default_colors()
        rich = curses.COLORS >= 256
        shades = (80 if rich else curses.COLOR_CYAN,
                  103 if rich else curses.COLOR_BLUE,
                  255 if rich else curses.COLOR_WHITE)
        for number, shade in enumerate(shades, 1):
            curses.init_pair(number, shade, -1)
        self.accent = curses.color_pair(1)
        self.muted = curses.color_pair(2)
        self.plain = curses.color_pair(3)
        curses.mousemask(curses.BUTTON1_PRESSED | curses.BUTTON1_CLICKED)
        curses.mouseinterval(0)

    def size(self):
        return self.screen.getmaxyx()

    def text(self, y, x, value, style=None):
        height, width = self.size()
        if 0 <= y < height and 0 <= x < width - 1:
            try:
                self.screen.addstr(y, x, value[:width - 1 - x],
                                   self.plain if style is None else style)
            except curses.error:
                return

    def box(self, y, x, height, width, title=""):
        edge = "─" * (width - 2)
        self.text(y, x, f"╭{edge}╮", self.muted)
        for row in range(y + 1, y + height - 1):
            self.text(row, x, "│" + " " * (width - 2) + "│", self.muted)
        self.text(y + height - 1, x, f"╰{edge}╯", self.muted)
        if title:
            self.text(y, x + 2, f" {title} ", self.accent | curses.A_BOLD)

    def pill_rows(self, labels, width):
        """Group button labels into rows that fit the given width."""
        rows, used = [[]], 0
        for index, label in enumerate(labels):
            size = len(label) + 6
            if rows[-1] and used + size > width:
                rows.append([])
                used = 0
            rows[-1].append((index, f"[ {label} ]"))
            used += size
        return rows

    def pills(self, y, x, width, labels, selected):
        for offset, row in enumerate(self.pill_rows(labels, width)):
            total = sum(len(pill) + 2 for _, pill in row) - 2
            column = x + max(0, (width - total) // 2)
            for index, pill in row:
                style = self.accent
                if index == selected:
                    style |= curses.A_REVERSE | curses.A_BOLD
                self.text(y + offset, column, pill, style)
                self.hits.append((y + offset, column, column + len(pill), index))
                column += len(pill) + 2

    def key(self):
        """Return a key, or ("tap", y, x) for a screen tap."""
        try:
            key = self.screen.get_wch()
        except curses.error:
            return None
        if key == curses.KEY_MOUSE:
            try:
                _, x, y, _, _ = curses.getmouse()
            except curses.error:
                return None
            return ("tap", y, x)
        return key

    def tapped(self, key):
        """Return the id of the pill or row under a tap, if any."""
        if isinstance(key, tuple):
            for y, left, right, ident in self.hits:
                if key[1] == y and left <= key[2] < right:
                    return ident
        return None

    def popup(self, title, message, buttons=("OK",)):
        """Show a centred modal and return the chosen button's index."""
        selected = 0
        while True:
            height, width = self.size()
            wide = max(20, min(width - 2, 46))
            lines = []
            for part in message.split("\n"):
                lines += textwrap.wrap(part, wide - 4) or [""]
            rows = len(self.pill_rows(buttons, wide - 4))
            lines = lines[:max(1, height - rows - 4)]
            tall = len(lines) + rows + 4
            top, left = max(0, (height - tall) // 2), max(0, (width - wide) // 2)
            self.box(top, left, tall, wide, title)
            for row, line in enumerate(lines):
                self.text(top + 2 + row, left + 2, line)
            self.hits = []
            self.pills(top + tall - rows - 1, left + 2, wide - 4, buttons, selected)
            self.screen.refresh()
            key = self.key()
            choice = self.tapped(key)
            if choice is not None:
                return choice
            if key in (curses.KEY_LEFT, curses.KEY_UP):
                selected = (selected - 1) % len(buttons)
            elif key in (curses.KEY_RIGHT, curses.KEY_DOWN, "\t"):
                selected = (selected + 1) % len(buttons)
            elif key in ENTER_KEYS:
                return selected

    def ask_name(self):
        """Ask for a script name. An empty answer cancels."""
        name = ""
        while True:
            height, width = self.size()
            wide = max(20, min(width - 2, 46))
            top, left = max(0, height // 2 - 4), max(0, (width - wide) // 2)
            self.box(top, left, 6, wide, "New script")
            self.text(top + 2, left + 2, ("> " + name + "▏")[-(wide - 4):])
            self.text(top + 4, left + 2, "Enter: create (empty cancels)", self.muted)
            self.screen.refresh()
            key = self.key()
            if key in ENTER_KEYS:
                return name
            if key in BACK_KEYS:
                name = name[:-1]
            elif isinstance(key, str) and (key.isalnum() or key in "_-."):
                name += key


class BasicEditor:
    """A plain built-in editor, used when fang_pad.py is not installed."""

    def __init__(self, ui, path):
        self.ui, self.path = ui, path
        with open(path, encoding="utf-8", errors="replace") as handle:
            self.lines = handle.read().expandtabs(4).split("\n")
        self.row = self.col = self.top = 0
        self.pill = None
        self.dirty = False

    def save(self):
        write_text(self.path, "\n".join(self.lines))
        self.dirty = False

    def draw(self):
        ui = self.ui
        height, width = ui.size()
        room = max(1, height - 4)
        self.top = max(min(self.top, self.row), self.row - room + 1)
        shift = max(0, self.col - (width - 9))
        ui.screen.erase()
        mark = " •" if self.dirty else ""
        ui.text(0, 1, os.path.basename(self.path) + mark, ui.accent | curses.A_BOLD)
        for y, line in enumerate(self.lines[self.top:self.top + room]):
            number = self.top + y
            ui.text(y + 1, 0, f"{number + 1:>3} ", ui.muted)
            ui.text(y + 1, 5, line[shift:])
            if number == self.row and self.pill is None:
                under = line[self.col:self.col + 1] or " "
                ui.text(y + 1, 5 + self.col - shift, under, curses.A_REVERSE)
        ui.hits = []
        ui.pills(height - 2, 0, width - 1, ["Save", "Run", "Back"], self.pill)
        ui.screen.refresh()
        return shift

    def type_key(self, key):
        line = self.lines[self.row]
        head, tail = line[:self.col], line[self.col:]
        if key in ENTER_KEYS:
            indent = len(head) - len(head.lstrip(" "))
            if head.rstrip().endswith(":"):
                indent += 4
            self.lines[self.row:self.row + 1] = [head, " " * indent + tail]
            self.row, self.col = self.row + 1, indent
        elif key in BACK_KEYS:
            if self.col:
                self.lines[self.row] = head[:-1] + tail
                self.col -= 1
            elif self.row:
                self.row -= 1
                self.col = len(self.lines[self.row])
                self.lines[self.row] += self.lines.pop(self.row + 1)
        elif isinstance(key, str) and (key == "\t" or key.isprintable()):
            added = "    " if key == "\t" else key
            self.lines[self.row] = head + added + tail
            self.col += len(added)
        else:
            return
        self.dirty = True

    def run(self):
        while True:
            shift = self.draw()
            key = self.ui.key()
            choice = self.ui.tapped(key)
            if choice is None and key in ENTER_KEYS:
                choice = self.pill
            if choice == 0:
                self.save()
            elif choice == 1:
                self.save()
                return "run"
            elif choice == 2:
                answer = 1 if not self.dirty else self.ui.popup(
                    "Unsaved changes", "Save before leaving?",
                    ("Save", "Discard", "Stay"))
                if answer == 0:
                    self.save()
                if answer != 2:
                    return None
            elif isinstance(key, tuple):
                if 1 <= key[1] < self.ui.size()[0] - 3:
                    self.row = min(len(self.lines) - 1, self.top + key[1] - 1)
                    self.col, self.pill = max(0, key[2] - 5 + shift), None
            elif self.pill is not None:
                if key in (curses.KEY_LEFT, curses.KEY_RIGHT):
                    self.pill = (self.pill + (1 if key == curses.KEY_RIGHT else -1)) % 3
                elif key == curses.KEY_UP:
                    self.pill = None
            elif key == curses.KEY_UP:
                self.row = max(0, self.row - 1)
            elif key == curses.KEY_DOWN:
                if self.row == len(self.lines) - 1:
                    self.pill = 0
                else:
                    self.row += 1
            elif key == curses.KEY_LEFT:
                self.col = max(0, self.col - 1)
            elif key == curses.KEY_RIGHT:
                self.col += 1
            else:
                self.type_key(key)
            self.col = min(self.col, len(self.lines[self.row]))


class KraitApp:
    """Home screen, mode switching and script running."""

    def __init__(self, ui):
        self.ui = ui
        self.state = load_state()
        self.cursor = 0
        self.pill = None

    def part(self, module, function, *args):
        """Call a function from another part. Returns (found, result)."""
        try:
            action = getattr(importlib.import_module(module), function)
            return True, action(self.ui, *args)
        except ModuleNotFoundError as err:
            if err.name == module:
                return False, None
            self.ui.popup("Missing module", str(err))
        except Exception as err:
            self.ui.popup("Something went wrong", f"{module}.py: {err}")
        return True, None

    def welcome(self):
        choice = self.ui.popup(
            "Welcome", "Welcome to KraitPy by files2play.\n\n"
            "How would you like to start?", tuple(MODES.values()))
        self.state["mode"] = list(MODES)[choice]
        save_state(self.state)

    def switch_mode(self):
        choice = self.ui.popup(
            "Modes", f"You are in {MODES[self.state['mode']]}.\n\n"
            "Runner: write and run your own scripts.\n"
            "Learner: guided, step-by-step chapters.",
            (*MODES.values(), "Back"))
        if choice < len(MODES):
            self.state["mode"] = list(MODES)[choice]
            self.cursor, self.pill = 0, None
            save_state(self.state)

    def items(self):
        entries = []
        if self.state["mode"] == "learner":
            entries.append(("learn", "▸ Continue learning"))
        entries.append(("new", "+ New script"))
        if os.path.exists(os.path.join(APP_DIR, "pit_forge.py")):
            entries.append(("studio", "◇ Mini-Studio"))
        names = sorted(n for n in os.listdir(SCRIPT_DIR) if n.endswith(".py"))
        return entries + [("file", name) for name in names]

    def selected_path(self):
        name = self.state.get("last_file")
        path = os.path.join(SCRIPT_DIR, name) if name else ""
        if os.path.isfile(path):
            return path
        self.ui.popup("Pick a script", "Open or create a script first.")
        return None

    def draw(self, entries):
        ui = self.ui
        height, width = ui.size()
        ui.screen.erase()
        ui.box(0, 0, 3, width - 1, "KraitPy")
        ui.text(1, 2, f"{MODES[self.state['mode']]} · by files2play", ui.muted)
        rows = len(ui.pill_rows(NAV, width - 1))
        room = max(1, height - rows - 5)
        start = max(0, self.cursor - room + 1)
        ui.hits = []
        for y, (kind, label) in enumerate(entries[start:start + room], 4):
            index = start + y - 4
            style = ui.plain
            if index == self.cursor and self.pill is None:
                style = ui.accent | curses.A_REVERSE
            elif kind == "file" and label == self.state.get("last_file"):
                style = ui.accent | curses.A_BOLD
            ui.text(y, 2, f" {label} ".ljust(width - 5), style)
            ui.hits.append((y, 2, width - 3, 100 + index))
        ui.pills(height - rows - 1, 0, width - 1, NAV, self.pill)
        ui.screen.refresh()

    def open_file(self, name):
        self.state["last_file"] = name
        save_state(self.state)
        path = os.path.join(SCRIPT_DIR, name)
        found, result = self.part("fang_pad", "edit", path)
        if not found:
            result = BasicEditor(self.ui, path).run()
        if result == "run":
            self.run_script(path)

    def new_script(self):
        name = self.ui.ask_name().strip(".")
        if not name:
            return
        if not name.endswith(".py"):
            name += ".py"
        path = os.path.join(SCRIPT_DIR, name)
        if not os.path.exists(path):
            write_text(path, 'print("Hello from KraitPy")\n')
        self.open_file(name)

    def check(self, path):
        if self.part("fang_pad", "check", path)[0]:
            return
        try:
            with open(path, "rb") as handle:
                compile(handle.read(), path, "exec")
        except (SyntaxError, ValueError) as err:
            line = getattr(err, "lineno", "?")
            self.ui.popup("Check", f"Line {line}: {getattr(err, 'msg', err)}")
        else:
            self.ui.popup("Check", "No syntax problems found.")

    def run_script(self, path):
        curses.def_prog_mode()
        curses.endwin()
        print("\033[2J\033[H\033[36m╭─ Output\033[0m", flush=True)
        handle, report = tempfile.mkstemp(suffix=".json")
        os.close(handle)
        started = time.perf_counter()
        child = subprocess.Popen(
            [sys.executable, "-u", "-c", RUNNER, report, path], cwd=SCRIPT_DIR)
        while True:
            try:
                code = child.wait()
                break
            except KeyboardInterrupt:
                continue
        elapsed = time.perf_counter() - started
        try:
            with open(report, encoding="utf-8") as saved:
                error = json.load(saved)
        except (OSError, ValueError):
            error = None
        os.remove(report)
        print(f"\n\033[36m╰─ Finished in {elapsed:.2f}s\033[0m")
        if error:
            where = f" on line {error['line']}" if error["line"] else ""
            print(f"\n\033[1mThere is a problem{where}.\033[0m")
            print(EXPLAIN.get(error["type"], "The program stopped with an error."))
            print(f"\033[2mDetail: {error['msg'] or error['type']}\033[0m")
        elif code:
            print(f"The program ended early (exit code {code}).")
        try:
            input("\nPress Enter to return ")
        except (EOFError, KeyboardInterrupt):
            print()
        curses.reset_prog_mode()
        self.ui.screen.clear()

    def activate(self, choice, entries):
        """Handle a selected pill (0-3) or list row (100+). False exits."""
        if choice >= 100:
            self.cursor, self.pill = choice - 100, None
            kind, label = entries[self.cursor]
            if kind == "file":
                self.open_file(label)
            elif kind == "new":
                self.new_script()
            elif kind == "studio":
                self.part("pit_forge", "open_studio", self.state)
            elif not self.part("venom_path", "start", self.state, save_state)[0]:
                self.ui.popup("Lessons not installed",
                              "Add venom_path.py to this folder to start the chapters.")
        elif NAV[choice] == "Exit":
            return False
        elif NAV[choice] == "Modes":
            self.switch_mode()
        else:
            path = self.selected_path()
            if path:
                (self.check if NAV[choice] == "Check" else self.run_script)(path)
        return True

    def loop(self):
        if self.state.get("mode") not in MODES:
            self.ui.screen.erase()
            self.welcome()
        running = True
        while running:
            entries = self.items()
            self.cursor = min(self.cursor, len(entries) - 1)
            self.draw(entries)
            key = self.ui.key()
            choice = self.ui.tapped(key)
            if choice is None and key in ENTER_KEYS:
                choice = 100 + self.cursor if self.pill is None else self.pill
            if choice is not None:
                running = self.activate(choice, entries)
            elif key == curses.KEY_DOWN and self.pill is None:
                if self.cursor == len(entries) - 1:
                    self.pill = 0
                else:
                    self.cursor += 1
            elif key == curses.KEY_UP:
                if self.pill is None:
                    self.cursor = max(0, self.cursor - 1)
                self.pill = None
            elif key in (curses.KEY_LEFT, curses.KEY_RIGHT):
                step = 1 if key == curses.KEY_RIGHT else -1
                self.pill = 0 if self.pill is None else (self.pill + step) % len(NAV)


def main():
    locale.setlocale(locale.LC_ALL, "")
    os.makedirs(SCRIPT_DIR, exist_ok=True)
    sys.path.insert(0, APP_DIR)
    os.environ.setdefault("ESCDELAY", "25")
    try:
        curses.wrapper(lambda screen: KraitApp(UI(screen)).loop())
    except KeyboardInterrupt:
        print("KraitPy closed.")


if __name__ == "__main__":
    main()
