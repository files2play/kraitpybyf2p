"""venom_path - KraitPy's adaptive learning journey.

Part 3 of 4. Used by krait.py through:  start(ui, state, save)

A chapter is a dictionary:
    {"title": str,
     "turns": [(heading, explanation, example_code), ...],
     "task": {"prompt": [short lines], "hint": str, "solution": str,
              "needs": [ast node names such as "For" or "If"]}}
The expected output of a task is whatever its solution prints.
"""
import ast
try:
    import curses
    _KEY_ENTER = _KEY_ENTER
    _KEY_BACKSPACE = _KEY_BACKSPACE
except ImportError:
    curses = None
    _KEY_ENTER = 10
    _KEY_BACKSPACE = 127
import os
import random
import re
import subprocess
import sys
import textwrap

import fang_pad
from krait import EXPLAIN

APP_DIR = os.path.dirname(os.path.abspath(__file__))
LESSON_DIR = os.path.join(APP_DIR, "lessons")
ENTER_KEYS = ("\n", "\r", _KEY_ENTER)
START_AT = {1: 0, 2: 2, 3: 3}

CHEERS = [
    "Not yet, and that's fine. Every coder has stood right here.",
    "Good try! Mistakes are how your brain takes notes.",
    "You showed up and typed it. That already counts.",
    "Close doors lead to better reading. Look once more.",
    "Take a breath. Small fixes often solve big puzzles.",
    "Nice effort! One more careful look could do it.",
    "Bugs are shy. Read slowly and you'll spot it.",
    "You're learning something right now, even if it feels slow.",
    "Professionals get this wrong too, many times a day.",
    "Keep going. Your next attempt starts with more knowledge.",
    "That was a brave first shot. Let's polish it.",
    "No rush here. Your pace is the right pace.",
    "Almost is a real place on the way to done.",
    "Curiosity beats perfection. Try a small change.",
    "I like that you're trying. Have another go!",
    "Read your code aloud once. It helps more than you'd think.",
]

QUESTIONS = [
    ("What does  print(2 + 3)  show?", ["2 + 3", "5", "23", "I'm not sure"], 1),
    ("Which line creates a variable?",
     ["age == 10", "var age", "age = 10", "I'm not sure"], 2),
    ("How many times does  for i in range(3):  repeat?",
     ["3", "2", "4", "I'm not sure"], 0),
]


def chapter(title, turns, prompt, hint, solution, needs=()):
    task = {"prompt": prompt, "hint": hint, "solution": solution,
            "needs": list(needs)}
    return {"title": title, "turns": turns, "task": task}


CHAPTERS = [
    chapter("First Steps & Output", [
        ("Meet print", "print() shows a message on the screen.",
         'print("Hi there")'),
        ("Text needs quotes", "Text is called a string. Wrap it in quotes.",
         "print('Python is fun')"),
        ("Order matters", "Python runs lines from top to bottom.",
         'print("First")\nprint("Second")')],
        ["Print these two lines:", "Hello, KraitPy!", "I am learning"],
        "Use two print() calls, one for each line, with quotes.",
        'print("Hello, KraitPy!")\nprint("I am learning")'),
    chapter("Variables & Data", [
        ("Name your data", "A variable is a name that remembers a value.",
         'city = "Pune"\nprint(city)'),
        ("Numbers", "Numbers need no quotes, and you can do maths.",
         "apples = 3\nprint(apples * 2)"),
        ("Mix text and values", "An f-string puts values inside text.",
         'age = 12\nprint(f"I am {age}")')],
        ["Make price = 20 and qty = 3.", "Print: Total: 60",
         "(calculate it, don't type 60)"],
        'Multiply price by qty inside an f-string: f"Total: {price * qty}"',
        'price = 20\nqty = 3\nprint(f"Total: {price * qty}")', ["Assign", "Mult"]),
    chapter("Making Decisions with If/Else", [
        ("Asking a question", "if runs a block only when something is true.",
         'if 5 > 2:\n    print("Yes")'),
        ("Otherwise", "else handles every other case.",
         'rain = False\nif rain:\n    print("Umbrella")\nelse:\n    print("Sun")'),
        ("More choices", "elif adds another test. == means 'equals'.",
         'n = 0\nif n > 0:\n    print("plus")\nelif n == 0:\n    print("zero")')],
        ["Set marks = 72.", "Print Pass if marks is 40 or",
         "more, otherwise print Fail."],
        "Write: if marks >= 40:  then an else: block.",
        'marks = 72\nif marks >= 40:\n    print("Pass")\nelse:\n    print("Fail")',
        ["If"]),
    chapter("Repeating Work with Loops", [
        ("The for loop", "for repeats a block once per item.",
         "for i in range(3):\n    print(i)"),
        ("Choosing the range", "range(2, 5) gives 2, 3, 4. The end is left out.",
         "for n in range(2, 5):\n    print(n)"),
        ("The while loop", "while repeats as long as its test stays true.",
         "x = 3\nwhile x > 0:\n    print(x)\n    x -= 1")],
        ["Use a loop to add 1 to 10.", "Print only the final total."],
        "Start with total = 0, loop over range(1, 11), add each number.",
        "total = 0\nfor n in range(1, 11):\n    total += n\nprint(total)",
        ["For|While"]),
    chapter("Lists & Dictionaries", [
        ("Lists", "A list keeps items in order. Counting starts at 0.",
         'pets = ["cat", "dog"]\nprint(pets[0])'),
        ("Growing a list", "append() adds an item to the end.",
         'pets = []\npets.append("fish")\nprint(pets)'),
        ("Dictionaries", "A dictionary pairs a key with a value.",
         'ages = {"Asha": 14}\nprint(ages["Asha"])')],
        ['Make a list: "tea", "milk".', 'Append "rice" to it.',
         'Make prices = {"rice": 50}.', "Print the list, then rice's price."],
        "Use items.append(...), then print(items) and print(prices['rice']).",
        'items = ["tea", "milk"]\nitems.append("rice")\n'
        'prices = {"rice": 50}\nprint(items)\nprint(prices["rice"])',
        ["List", "Dict"]),
    chapter("Reusable Functions", [
        ("Define once", "def creates a function. Call it by its name.",
         'def hello():\n    print("Hello")\n\nhello()'),
        ("Give it input", "Parameters let a function work with any value.",
         'def greet(name):\n    print(f"Hi {name}")\n\ngreet("Ravi")'),
        ("Get a result back", "return hands a value to the caller.",
         "def double(n):\n    return n * 2\n\nprint(double(4))")],
        ["Write square(n) that returns", "n times n. Print square(7)."],
        "Inside the function use: return n * n",
        "def square(n):\n    return n * n\n\nprint(square(7))",
        ["FunctionDef", "Return"]),
]


def all_chapters():
    """Core chapters plus any extras that pit_forge can find."""
    try:
        from pit_forge import load_chapters
    except ImportError:
        return list(CHAPTERS)
    return load_chapters(CHAPTERS)


def screen(ui, title, text, buttons):
    """Scrollable page with action pills. Returns the chosen button index."""
    top = pick = 0
    while True:
        height, width = ui.size()
        lines = []
        for part in text.split("\n"):
            indent = " " * (len(part) - len(part.lstrip()))
            lines += textwrap.wrap(part, max(10, width - 4),
                                   subsequent_indent=indent) or [""]
        rows = len(ui.pill_rows(buttons, width - 1))
        room = max(1, height - rows - 3)
        top = max(0, min(top, len(lines) - room))
        ui.screen.erase()
        ui.text(0, 1, title, ui.accent | curses.A_BOLD)
        for y, line in enumerate(lines[top:top + room], 2):
            ui.text(y, 2, line)
        if top + room < len(lines):
            ui.text(height - rows - 1, 2, "↓ more", ui.muted)
        ui.hits = []
        ui.pills(height - rows, 0, width - 1, buttons, pick)
        ui.screen.refresh()
        key = ui.key()
        choice = ui.tapped(key)
        if choice is not None:
            return choice
        if key in ENTER_KEYS:
            return pick
        if key == curses.KEY_UP:
            top -= 1
        elif key == curses.KEY_DOWN:
            top += 1
        elif key in (curses.KEY_LEFT, curses.KEY_RIGHT):
            pick = (pick + (1 if key == curses.KEY_RIGHT else -1)) % len(buttons)


def choose(ui, title, intro, options):
    """Vertical tappable list. Returns the chosen index."""
    pick = 0
    while True:
        height, width = ui.size()
        ui.screen.erase()
        ui.text(0, 1, title, ui.accent | curses.A_BOLD)
        lines = textwrap.wrap(intro, max(10, width - 4))
        for y, line in enumerate(lines, 2):
            ui.text(y, 2, line)
        first = len(lines) + 3
        room = max(1, height - first)
        start = max(0, pick - room + 1)
        ui.hits = []
        for y, label in enumerate(options[start:start + room], first):
            index = start + y - first
            style = ui.accent | curses.A_REVERSE if index == pick else ui.plain
            ui.text(y, 2, f" {label} ".ljust(width - 5), style)
            ui.hits.append((y, 2, width - 3, index))
        ui.screen.refresh()
        key = ui.key()
        choice = ui.tapped(key)
        if choice is not None:
            return choice
        if key in ENTER_KEYS:
            return pick
        if key in (curses.KEY_UP, curses.KEY_DOWN):
            pick = (pick + (1 if key == curses.KEY_DOWN else -1)) % len(options)


def assess(ui, progress):
    """Ask three questions and silently choose a starting point."""
    score = 0
    for number, (question, options, answer) in enumerate(QUESTIONS, 1):
        title = f"Getting to know you ({number} of {len(QUESTIONS)})"
        score += choose(ui, title, question, options) == answer
    progress["level"] = max(1, score)
    ui.popup("All set", "Thank you! Your learning path is ready.", ("Begin",))


def run_code(path):
    """Run a file quietly. Returns (output_lines, plain_error_or_None)."""
    try:
        done = subprocess.run(
            [sys.executable, path], capture_output=True, text=True,
            errors="replace", timeout=5, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return [], "The code ran too long. Check for a loop that never ends."
    output = [line.rstrip() for line in done.stdout.strip().split("\n")]
    if done.returncode == 0:
        return output, None
    last = (done.stderr.strip().split("\n") or [""])[-1]
    kind = last.split(":")[0]
    found = re.findall(re.escape(path) + r'", line (\d+)', done.stderr)
    where = f"Line {found[-1]}: " if found else ""
    return output, where + EXPLAIN.get(kind, "The program stopped with an error.")


def grade(path, task):
    """Return None if the task passes, else a short note on what differs."""
    reference = os.path.join(LESSON_DIR, ".answer.py")
    fang_pad.write_lines(reference, task["solution"].split("\n"))
    expected = run_code(reference)[0]
    os.remove(reference)
    output, error = run_code(path)
    if error:
        return error
    if output != expected:
        for number, want in enumerate(expected):
            got = output[number] if number < len(output) else "(nothing)"
            if got != want:
                return f"Output line {number + 1}\nExpected: {want}\nYours: {got}"
        return "Your code printed more lines than needed."
    with open(path, encoding="utf-8") as handle:
        tree = ast.parse(handle.read())
    used = {type(node).__name__ for node in ast.walk(tree)}
    for need in task.get("needs", []):
        if not used.intersection(need.split("|")):
            return f"The output is right, but practise using: {need.replace('|', ' or ')}"
    return None


def cheer(progress):
    """Pick an encouraging line that wasn't used recently."""
    recent = progress.get("recent", [])
    pick = random.choice([i for i in range(len(CHEERS)) if i not in recent])
    progress["recent"] = (recent + [pick])[-8:]
    return CHEERS[pick]


def retry(ui, progress, key, task, path, note):
    """The four-stage response to a wrong answer."""
    tries = progress.setdefault("tries", {})
    tries[key] = count = tries.get(key, 0) + 1
    if count == 1:
        ui.popup("Keep going", cheer(progress), ("Try Again",))
    elif count == 2:
        ui.popup("Have another look", "This didn't match yet.\n\n" + note,
                 ("Try Again",))
    elif count == 3:
        screen(ui, "Hint unlocked", task["hint"] + "\n\n" + note, ("Got It",))
    else:
        choice = ui.popup("Need a hand?", note + "\n\nHint: " + task["hint"],
                          ("Auto-Fix Task", "Cancel & Try Myself"))
        if choice == 0:
            fang_pad.write_lines(path, task["solution"].split("\n"))
            ui.popup("Filled in", "Read each line, then tap Run to continue.")
        else:
            ui.popup("That's the spirit!",
                     "I'm truly proud of you for sticking with it. That grit is "
                     "what turns beginners into programmers. You've got this!",
                     ("Back to my code",))


def do_task(ui, state, save, index, data):
    """Coding milestone. Returns True once passed."""
    task, progress = data["task"], state["progress"]
    path = os.path.join(LESSON_DIR, f"chapter_{index + 1}.py")
    brief = "\n".join(task["prompt"])
    if screen(ui, "Your coding task", brief + "\n\nTap Run in the editor to "
              "submit.", ("Write Code", "Back")):
        return False
    if not os.path.exists(path):
        header = [f"# {line}" for line in task["prompt"]]
        fang_pad.write_lines(path, header + ["", ""])
    while True:
        if fang_pad.edit(ui, path) != "run":
            return False
        note = grade(path, task)
        if note is None:
            return True
        retry(ui, progress, str(index), task, path, note)
        save(state)


def study(ui, state, save, chapters, index):
    """Walk through the learn turns, then the task."""
    data, turn = chapters[index], 0
    total = len(data["turns"]) + 1
    while True:
        while turn < len(data["turns"]):
            heading, idea, example = data["turns"][turn]
            code = "\n".join("  " + line for line in example.split("\n"))
            title = f"{heading}  ({turn + 1}/{total})"
            buttons = ("Next", "Previous", "Chapters")
            choice = screen(ui, title, f"{idea}\n\nExample:\n\n{code}", buttons)
            if choice == 2:
                return
            turn = turn + 1 if choice == 0 else max(0, turn - 1)
        if do_task(ui, state, save, index, data):
            break
        if ui.popup("Task waiting", "Pass this task to unlock what comes next.",
                    ("Review Lesson", "Chapters")):
            return
        turn = 0
    passed = state["progress"].setdefault("passed", [])
    if index not in passed:
        passed.append(index)
    save(state)
    ending = ("You finished every chapter. Wonderful work!"
              if len(passed) >= len(chapters) else "Chapter complete. Well done!")
    ui.popup("You did it", ending, ("Continue",))


def start(ui, state, save):
    """Entry point used by krait.py."""
    os.makedirs(LESSON_DIR, exist_ok=True)
    progress = state.setdefault("progress", {})
    if "level" not in progress:
        assess(ui, progress)
        save(state)
    while True:
        chapters = all_chapters()
        passed = progress.get("passed", [])
        first = START_AT.get(progress["level"], 0)
        unlocked = [i <= first or i in passed or i - 1 in passed
                    for i in range(len(chapters))]
        labels = []
        for i, data in enumerate(chapters):
            mark = "✓" if i in passed else "▸" if unlocked[i] else "·"
            labels.append(f"{mark} {i + 1}. {data['title']}")
        pick = choose(ui, "Your chapters", "Pick up where you like.",
                      labels + ["← Back home"])
        if pick == len(chapters):
            return
        if unlocked[pick]:
            study(ui, state, save, chapters, pick)
        else:
            ui.popup("Locked for now", "Finish the chapter before this one first.")
