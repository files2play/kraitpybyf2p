import traceback as _tb
from kivy.app import App as _BaseApp
from kivy.uix.textinput import TextInput as _CrashBox

def _show_fatal(err_txt):
    class FatalApp(_BaseApp):
        def build(self):
            return _CrashBox(text="KraitPy Startup Error:\n\n" + err_txt, readonly=True)
    FatalApp().run()

try:
    """KraitPy Android UI by files2play - Native Kivy App wrapping KraitPy core."""
    import ast
    import io
    import os
    import queue
    import re
    import sys
    import threading
    import time
    import traceback

    from kivy.app import App
    from kivy.clock import Clock
    from kivy.core.window import Window
    from kivy.graphics import Color, RoundedRectangle
    from kivy.metrics import dp
    from kivy.uix.boxlayout import BoxLayout
    from kivy.uix.button import Button
    from kivy.uix.label import Label
    from kivy.uix.modalview import ModalView
    from kivy.uix.scrollview import ScrollView
    from kivy.uix.textinput import TextInput

    APP_DIR = os.path.dirname(os.path.abspath(__file__))
    if APP_DIR not in sys.path:
        sys.path.insert(0, APP_DIR)

    import fang_pad
    import krait
    import pit_forge
    import venom_path

    SCRIPT_DIR = os.path.join(APP_DIR, "scripts")
    LESSON_DIR = os.path.join(APP_DIR, "lessons")
    os.makedirs(SCRIPT_DIR, exist_ok=True)
    os.makedirs(LESSON_DIR, exist_ok=True)

    Window.softinput_mode = "below_target"

    BG = (0.09, 0.11, 0.14, 1)
    SURFACE = (0.14, 0.17, 0.21, 1)
    CARD = (0.18, 0.22, 0.27, 1)
    ACCENT = (0.24, 0.68, 0.62, 1)
    ACCENT_DARK = (0.16, 0.45, 0.42, 1)
    TEXT = (0.93, 0.95, 0.97, 1)
    MUTED = (0.62, 0.68, 0.75, 1)


    class PillButton(Button):
        def __init__(self, bg=CARD, fg=TEXT, **kwargs):
            super().__init__(**kwargs)
            self.background_normal = ""
            self.background_down = ""
            self.background_color = (0, 0, 0, 0)
            self.color = fg
            self.font_size = dp(14)
            self.bold = True
            self._bg = bg
            with self.canvas.before:
                self._color = Color(*bg)
                self._rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(10)])
            self.bind(pos=self._sync, size=self._sync, state=self._press)

        def _sync(self, *_):
            self._rect.pos = self.pos
            self._rect.size = self.size

        def _press(self, *_):
            r, g, b, a = self._bg
            factor = 0.8 if self.state == "down" else 1.0
            self._color.rgba = (r * factor, g * factor, b * factor, a)


    class CodeInput(TextInput):
        def __init__(self, **kwargs):
            super().__init__(**kwargs)
            self.background_color = SURFACE
            self.foreground_color = TEXT
            self.cursor_color = ACCENT
            self.selection_color = (0.24, 0.68, 0.62, 0.35)

            self.font_size = dp(15)
            self.padding = [dp(12), dp(12), dp(12), dp(12)]
            self.multiline = True
            self.auto_indent = False
            self.use_bubble = False
            self.use_handles = False
            self.input_type = "text"
            self.keyboard_suggestions = False

        def insert_text(self, substring, from_undo=False):
            if substring == "\n" and not from_undo:
                row = self.cursor_row
                lines = self.text.split("\n")
                line = lines[row] if row < len(lines) else ""
                head = line[:self.cursor_col]
                indent = len(head) - len(head.lstrip(" "))
                code = fang_pad.mask([head])[0][0].strip()
                if code.endswith((":", "(", "[", "{")):
                    indent += 4
                elif re.match(r"(return|pass|break|continue|raise)\b", code):
                    indent = max(0, indent - 4)
                return super().insert_text("\n" + (" " * indent), from_undo=from_undo)
            if substring == "\t":
                return super().insert_text("    ", from_undo=from_undo)
            return super().insert_text(substring, from_undo=from_undo)


    class KraitPyAndroid(App):
        def build(self):
            Window.clearcolor = BG
            self.title = "KraitPy"
            self.state = krait.load_state()
            self.before_fix = None
            self.root_box = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(10))
            self.show_home()
            Clock.schedule_once(lambda *_: self.startup_choice(), 0.25)
            return self.root_box

        def clear_screen(self):
            self.root_box.clear_widgets()

        def header(self, title, subtitle=""):
            box = BoxLayout(orientation="vertical", size_hint_y=None, height=dp(58), spacing=dp(2))
            t = Label(text=title, font_size=dp(20), bold=True, color=TEXT, halign="left", valign="middle")
            t.bind(size=t.setter("text_size"))
            box.add_widget(t)
            if subtitle:
                s = Label(text=subtitle, font_size=dp(12), color=MUTED, halign="left", valign="middle")
                s.bind(size=s.setter("text_size"))
                box.add_widget(s)
            return box

        def popup(self, title, body, buttons=None):
            view = ModalView(size_hint=(0.9, None), height=dp(320), auto_dismiss=False)
            box = BoxLayout(orientation="vertical", padding=dp(14), spacing=dp(10))
            box.add_widget(self.header(title))
            msg = TextInput(text=body, readonly=True, font_size=dp(14), background_color=SURFACE, foreground_color=TEXT)
            box.add_widget(msg)
            row = BoxLayout(spacing=dp(8), size_hint_y=None, height=dp(44))
            for label, cb in (buttons or [("OK", None)]):
                b = PillButton(text=label, bg=ACCENT if cb else CARD, fg=BG if cb else TEXT)
                def _tap(_, fn=cb):
                    view.dismiss()
                    if fn:
                        fn()
                b.bind(on_release=_tap)
                row.add_widget(b)
            box.add_widget(row)
            view.add_widget(box)
            view.open()

        def ask_text(self, title, default="", on_done=None):
            view = ModalView(size_hint=(0.9, None), height=dp(210), auto_dismiss=False)
            box = BoxLayout(orientation="vertical", padding=dp(14), spacing=dp(10))
            box.add_widget(self.header(title))
            inp = TextInput(text=default, multiline=False, font_size=dp(15), background_color=SURFACE, foreground_color=TEXT, cursor_color=ACCENT)
            box.add_widget(inp)
            row = BoxLayout(spacing=dp(8), size_hint_y=None, height=dp(44))
            for label, ok in [("Cancel", False), ("Confirm", True)]:
                b = PillButton(text=label, bg=ACCENT if ok else CARD, fg=BG if ok else TEXT)
                def _go(_, is_ok=ok):
                    val = inp.text.strip()
                    view.dismiss()
                    if is_ok and on_done:
                        on_done(val)
                b.bind(on_release=_go)
                row.add_widget(b)
            box.add_widget(row)
            view.add_widget(box)
            view.open()

        def startup_choice(self):
            self.popup("Welcome to KraitPy", "Choose how you want to start:", [
                ("Runner Mode", self.show_home),
                ("Learner Mode", self.start_assessment),
            ])

        def show_home(self):
            self.clear_screen()
            self.root_box.add_widget(self.header("KraitPy", "Python Runner · Guided Learner · Mini-Studio"))
            for title, bg, fg, fn in [
                ("+ New Script", ACCENT, BG, lambda: self.ask_text("New Script Name", "hello.py", self._create_script)),
                ("Learner Mode (Guided)", ACCENT_DARK, TEXT, self.show_chapters),
                ("Mini-Studio (SQLite & HTTP)", CARD, TEXT, self.show_studio),
            ]:
                b = PillButton(text=title, bg=bg, fg=fg, size_hint_y=None, height=dp(48))
                b.bind(on_release=lambda _, f=fn: f())
                self.root_box.add_widget(b)
            scroll = ScrollView()
            listing = BoxLayout(orientation="vertical", spacing=dp(8), size_hint_y=None)
            listing.bind(minimum_height=listing.setter("height"))
            for name in sorted(os.listdir(SCRIPT_DIR)):
                if name.endswith(".py"):
                    p = os.path.join(SCRIPT_DIR, name)
                    b = PillButton(text=name, bg=SURFACE, fg=TEXT, size_hint_y=None, height=dp(44))
                    b.bind(on_release=lambda _, path=p, n=name: self.open_editor(path, title=n, on_back=self.show_home))
                    listing.add_widget(b)
            scroll.add_widget(listing)
            self.root_box.add_widget(scroll)

        def _create_script(self, name):
            if not name:
                return
            if not name.endswith(".py"):
                name += ".py"
            path = os.path.join(SCRIPT_DIR, name)
            if not os.path.exists(path):
                fang_pad.write_lines(path, ["print('Hello, KraitPy!')"])
            self.open_editor(path, title=name, on_back=self.show_home)

        def open_editor(self, path, title=None, on_back=None, on_submit=None):
            self.clear_screen()
            self.before_fix = None
            self.root_box.add_widget(self.header(title or os.path.basename(path), "Smart indent ON · Autocorrect OFF"))
            editor = CodeInput(text="\n".join(fang_pad.read_lines(path)))
            self.root_box.add_widget(editor)

            sym_bar = BoxLayout(spacing=dp(5), size_hint_y=None, height=dp(40))
            for sym in fang_pad.SYMBOLS:
                b = PillButton(text=sym, bg=SURFACE, fg=ACCENT)
                def _ins(_, s=sym):
                    editor.focus = True
                    if s == "Tab":
                        editor.insert_text("    ")
                    elif len(s) == 2:
                        editor.insert_text(s)
                        editor.do_cursor_movement("cursor_left")
                    else:
                        editor.insert_text(s)
                b.bind(on_release=_ins)
                sym_bar.add_widget(b)
            self.root_box.add_widget(sym_bar)

            act_bar = BoxLayout(spacing=dp(6), size_hint_y=None, height=dp(44))
            def _check():
                fixed, issues = fang_pad.inspect(editor.text.split("\n"))
                if not issues:
                    self.popup("Check Code", "The last 10 lines look good.")
                    return
                msg = "\n".join(f"Line {n + 1}: {t}" for n, t in issues[:6])
                def _apply():
                    self.before_fix = editor.text
                    editor.text = "\n".join(fixed)
                self.popup("Check Code", msg, [("Fix Now", _apply), ("Dismiss", None)])

            def _undo():
                if self.before_fix is not None:
                    editor.text = self.before_fix
                    self.before_fix = None
                else:
                    self.popup("Undo Fix", "No recent auto-fix to undo.")

            def _save():
                fang_pad.write_lines(path, editor.text.split("\n"))
                self.popup("Saved", f"{os.path.basename(path)} saved.")

            def _run():
                fang_pad.write_lines(path, editor.text.split("\n"))
                if on_submit:
                    on_submit(path)
                else:
                    self.run_script_screen(path, on_back=lambda: self.open_editor(path, title, on_back))

            def _back():
                fang_pad.write_lines(path, editor.text.split("\n"))
                (on_back or self.show_home)()

            for label, fn in [("Check Code", _check), ("Undo Fix", _undo), ("Save", _save), ("Run", _run), ("Back", _back)]:
                b = PillButton(text=label, bg=ACCENT if label == "Run" else CARD, fg=BG if label == "Run" else TEXT)
                b.bind(on_release=lambda _, f=fn: f())
                act_bar.add_widget(b)
            self.root_box.add_widget(act_bar)

        def run_script_screen(self, path, on_back):
            self.clear_screen()
            self.root_box.add_widget(self.header("Output", os.path.basename(path)))
            out_box = TextInput(
                text="Running...\n", readonly=True, 
                font_size=dp(14), background_color=SURFACE, foreground_color=TEXT,
                padding=[dp(12), dp(12)]
            )
            self.root_box.add_widget(out_box)

            in_row = BoxLayout(spacing=dp(6), size_hint_y=None, height=dp(42))
            in_field = TextInput(
                hint_text="Type input() here when requested...", multiline=False,
                font_size=dp(14), background_color=CARD, foreground_color=TEXT,
                cursor_color=ACCENT, padding=[dp(10), dp(10)]
            )
            send_btn = PillButton(text="Send", bg=ACCENT, fg=BG, size_hint_x=None, width=dp(80))
            in_row.add_widget(in_field)
            in_row.add_widget(send_btn)
            self.root_box.add_widget(in_row)

            back_btn = PillButton(text="← Back to Editor", bg=CARD, fg=TEXT, size_hint_y=None, height=dp(44))
            back_btn.bind(on_release=lambda *_: on_back())
            self.root_box.add_widget(back_btn)

            in_q = queue.Queue()
            send_btn.bind(on_release=lambda *_: (in_q.put(in_field.text), setattr(in_field, "text", "")))
            in_field.bind(on_text_validate=lambda *_: (in_q.put(in_field.text), setattr(in_field, "text", "")))

            def append(txt):
                Clock.schedule_once(lambda *_: setattr(out_box, "text", out_box.text + txt), 0)

            class StreamWriter(io.TextIOBase):
                def write(self, s):
                    append(s)
                    return len(s)

            def custom_input(prompt=""):
                if prompt:
                    append(str(prompt))
                val = in_q.get()
                append(val + "\n")
                return val

            def worker():
                Clock.schedule_once(lambda *_: setattr(out_box, "text", ""), 0)
                old_out, old_err = sys.stdout, sys.stderr
                sys.stdout = sys.stderr = StreamWriter()
                started = time.perf_counter()
                try:
                    with open(path, encoding="utf-8") as f:
                        code = f.read()
                    compiled = compile(code, path, "exec")
                    env = {"__name__": "__main__", "__file__": path, "input": custom_input}
                    exec(compiled, env, env)
                    elapsed = time.perf_counter() - started
                    append(f"\n── Finished in {elapsed:.2f}s ──\n")
                except SyntaxError as err:
                    append(f"\nLine {err.lineno}: {krait.EXPLAIN['SyntaxError']}\nDetail: {err.msg}\n")
                except Exception as err:
                    tb = traceback.extract_tb(err.__traceback__)
                    lines = [f.lineno for f in tb if f.filename == path]
                    where = f" on line {lines[-1]}" if lines else ""
                    kind = type(err).__name__
                    append(f"\nProblem{where}.\n{krait.EXPLAIN.get(kind, 'Program stopped.')}\nDetail: {err}\n")
                finally:
                    sys.stdout, sys.stderr = old_out, old_err

            threading.Thread(target=worker, daemon=True).start()

        def start_assessment(self):
            answers = []
            def ask_q(idx):
                if idx >= len(venom_path.QUESTIONS):
                    self.state.setdefault("progress", {})["level"] = max(1, sum(answers))
                    krait.save_state(self.state)
                    self.popup("All Set", "Thank you! Your learning path is ready.", [("Begin", self.show_chapters)], dismissible=False)
                    return
                self.clear_screen()
                q_text, opts, correct = venom_path.QUESTIONS[idx]
                self.root_box.add_widget(self.header(f"Quick Check ({idx + 1} of {len(venom_path.QUESTIONS)})", q_text))
                box = BoxLayout(orientation="vertical", spacing=dp(10), padding=[0, dp(10)])
                for opt_i, opt in enumerate(opts):
                    b = PillButton(text=opt, bg=CARD, fg=TEXT, size_hint_y=None, height=dp(50))
                    b.bind(on_release=lambda _, pick=opt_i: (answers.append(pick == correct), ask_q(idx + 1)))
                    box.add_widget(b)
                box.add_widget(Label())
                self.root_box.add_widget(box)
            ask_q(0)

        def show_chapters(self):
            self.clear_screen()
            progress = self.state.setdefault("progress", {})
            chapters = venom_path.all_chapters()
            passed = progress.get("passed", [])
            first = venom_path.START_AT.get(progress.get("level", 1), 0)
            unlocked = [i <= first or i in passed or i - 1 in passed for i in range(len(chapters))]
            self.root_box.add_widget(self.header("Your Chapters", "Tap an unlocked chapter to begin."))
            scroll = ScrollView()
            listing = BoxLayout(orientation="vertical", spacing=dp(8), size_hint_y=None)
            listing.bind(minimum_height=listing.setter("height"))
            for i, ch in enumerate(chapters):
                mark = "✓" if i in passed else ("▸" if unlocked[i] else "·")
                btn = PillButton(
                    text=f"{mark}  {i + 1}. {ch['title']}",
                    bg=ACCENT_DARK if i in passed else (CARD if unlocked[i] else SURFACE),
                    fg=TEXT if unlocked[i] else MUTED,
                    size_hint_y=None, height=dp(50),
                )
                if unlocked[i]:
                    btn.bind(on_release=lambda _, idx=i: self.study_turn(chapters, idx, 0))
                else:
                    btn.bind(on_release=lambda *_: self.popup("Locked for Now", "Complete the chapter before this one first."))
                listing.add_widget(btn)
            scroll.add_widget(listing)
            self.root_box.add_widget(scroll)
            back = PillButton(text="← Back Home", bg=CARD, fg=TEXT, size_hint_y=None, height=dp(44))
            back.bind(on_release=lambda *_: self.show_home())
            self.root_box.add_widget(back)

        def study_turn(self, chapters, ch_idx, turn_idx):
            data = chapters[ch_idx]
            turns = data["turns"]
            if turn_idx >= len(turns):
                self.show_task_brief(chapters, ch_idx)
                return
            heading, idea, example = turns[turn_idx]
            self.clear_screen()
            self.root_box.add_widget(self.header(f"{heading} ({turn_idx + 1}/{len(turns) + 1})", data["title"]))
            body = BoxLayout(orientation="vertical", spacing=dp(12), padding=dp(8))
            lbl = Label(text=idea, font_size=dp(16), color=TEXT, size_hint_y=None, halign="left", valign="top")
            lbl.bind(width=lambda w, width: setattr(w, "text_size", (width, None)))
            lbl.bind(texture_size=lambda w, ts: setattr(w, "height", ts[1] + dp(10)))
            body.add_widget(lbl)
            ex_box = TextInput(
                text=example, readonly=True,  font_size=dp(15),
                background_color=SURFACE, foreground_color=ACCENT, size_hint_y=None, height=dp(130), padding=[dp(12), dp(12)]
            )
            body.add_widget(ex_box)
            body.add_widget(Label())
            self.root_box.add_widget(body)
            nav = BoxLayout(spacing=dp(8), size_hint_y=None, height=dp(46))
            for label, fn in [
                ("Next →", lambda: self.study_turn(chapters, ch_idx, turn_idx + 1)),
                ("← Previous", lambda: self.study_turn(chapters, ch_idx, max(0, turn_idx - 1))),
                ("Chapters", self.show_chapters),
            ]:
                b = PillButton(text=label, bg=ACCENT if "Next" in label else CARD, fg=BG if "Next" in label else TEXT)
                b.bind(on_release=lambda _, f=fn: f())
                nav.add_widget(b)
            self.root_box.add_widget(nav)

        def show_task_brief(self, chapters, ch_idx):
            task = chapters[ch_idx]["task"]
            path = os.path.join(LESSON_DIR, f"chapter_{ch_idx + 1}.py")
            if not os.path.exists(path):
                fang_pad.write_lines(path, [f"# {line}" for line in task["prompt"]] + ["", ""])
            brief = "\n".join(task["prompt"]) + "\n\nTap Run inside the editor to check your solution."
            self.popup("Your Coding Task", brief, [
                ("Write Code", lambda: self.open_editor(
                    path, title=f"Task · Ch {ch_idx + 1}", on_back=self.show_chapters,
                    on_submit=lambda p: self.grade_task(chapters, ch_idx, p),
                )),
                ("Review Lesson", lambda: self.study_turn(chapters, ch_idx, 0)),
            ])

        def _exec_capture(self, code_str):
            buf, old = io.StringIO(), sys.stdout
            sys.stdout = buf
            try:
                env = {"__name__": "__main__"}
                exec(compile(code_str, "<task>", "exec"), env, env)
                return [line.rstrip() for line in buf.getvalue().strip().split("\n")], None
            except SyntaxError as err:
                return [], f"Line {err.lineno}: {krait.EXPLAIN['SyntaxError']}"
            except Exception as err:
                kind = type(err).__name__
                return [], krait.EXPLAIN.get(kind, f"{kind}: {err}")
            finally:
                sys.stdout = old

        def grade_task(self, chapters, ch_idx, path):
            task = chapters[ch_idx]["task"]
            expected, _ = self._exec_capture(task["solution"])
            with open(path, encoding="utf-8") as f:
                user_code = f.read()
            output, error = self._exec_capture(user_code)
            note = error
            if not note and output != expected:
                for idx, want in enumerate(expected):
                    got = output[idx] if idx < len(output) else "(nothing)"
                    if got != want:
                        note = f"Output line {idx + 1}\nExpected: {want}\nYours: {got}"
                        break
                if note is None:
                    note = "Your code printed more lines than needed."
            elif not note:
                used = {type(node).__name__ for node in ast.walk(ast.parse(user_code))}
                for need in task.get("needs", []):
                    if not used.intersection(need.split("|")):
                        note = f"The output matches, now practise using: {need.replace('|', ' or ')}"
                        break
            if note is None:
                passed = self.state.setdefault("progress", {}).setdefault("passed", [])
                if ch_idx not in passed:
                    passed.append(ch_idx)
                krait.save_state(self.state)
                msg = "You finished every chapter. Wonderful work!" if len(passed) >= len(chapters) else "Chapter complete. Well done!"
                self.popup("You Did It!", msg, [("Continue", self.show_chapters)], dismissible=False)
                return
            progress = self.state.setdefault("progress", {})
            tries = progress.setdefault("tries", {})
            tries[str(ch_idx)] = count = tries.get(str(ch_idx), 0) + 1
            krait.save_state(self.state)
            reopen = lambda: self.open_editor(
                path, title=f"Task · Ch {ch_idx + 1}", on_back=self.show_chapters,
                on_submit=lambda p: self.grade_task(chapters, ch_idx, p)
            )
            if count == 1:
                self.popup("Keep Going", venom_path.cheer(progress), [("Try Again", reopen)])
                krait.save_state(self.state)
            elif count == 2:
                self.popup("Have Another Look", "This didn't match yet.\n\n" + note, [("Try Again", reopen)])
            elif count == 3:
                self.popup("Hint Unlocked", f"Hint: {task['hint']}\n\n{note}", [("Got It", reopen)])
            else:
                def _autofix():
                    fang_pad.write_lines(path, task["solution"].split("\n"))
                    self.popup("Filled In", "Read each line carefully, then tap Run to continue.", [("Open Code", reopen)])
                def _try_myself():
                    self.popup("That's the Spirit!", "I'm truly proud of you for sticking with it. That grit is what turns learners into real programmers. You've got this!", [("Back to My Code", reopen)])
                self.popup("Need a Hand?", f"{note}\n\nHint: {task['hint']}", [("Auto-Fix Task", _autofix), ("Cancel & Try Myself", _try_myself)])

        def show_studio(self):
            self.clear_screen()
            self.root_box.add_widget(self.header("Mini-Studio", "Built-in SQLite & HTTP tools"))
            box = BoxLayout(orientation="vertical", spacing=dp(10), padding=[0, dp(10)])
            for label, fn in [
                ("SQLite Explorer", self.sqlite_explorer),
                ("HTTP Tester (GET)", lambda: self.ask_text("HTTP GET URL", "https://httpbin.org", on_done=self._send_http)),
                ("Extensions Status", self.ext_status),
            ]:
                b = PillButton(text=label, bg=CARD, fg=ACCENT, size_hint_y=None, height=dp(50))
                b.bind(on_release=lambda _, f=fn: f())
                box.add_widget(b)
            box.add_widget(Label())
            self.root_box.add_widget(box)
            back = PillButton(text="← Back Home", bg=CARD, fg=TEXT, size_hint_y=None, height=dp(44))
            back.bind(on_release=lambda *_: self.show_home())
            self.root_box.add_widget(back)

        def sqlite_explorer(self):
            self.clear_screen()
            self.root_box.add_widget(self.header("SQLite Explorer", "Tap a database or create practice one"))
            scroll = ScrollView()
            listing = BoxLayout(orientation="vertical", spacing=dp(8), size_hint_y=None)
            listing.bind(minimum_height=listing.setter("height"))
            b_sample = PillButton(text="+ Create Practice Database (sample.db)", bg=ACCENT_DARK, fg=TEXT, size_hint_y=None, height=dp(48))
            b_sample.bind(on_release=lambda *_: (pit_forge.make_sample(), self.sqlite_explorer()))
            listing.add_widget(b_sample)
            for db_path in pit_forge.find_databases():
                btn = PillButton(text=os.path.basename(db_path), bg=CARD, fg=TEXT, size_hint_y=None, height=dp(46))
                btn.bind(on_release=lambda _, p=db_path: self.ask_text(
                    f"SQL on {os.path.basename(p)}", "SELECT * FROM sqlite_master;",
                    on_done=lambda sql: self._run_sql(p, sql),
                ))
                listing.add_widget(btn)
            scroll.add_widget(listing)
            self.root_box.add_widget(scroll)
            back = PillButton(text="← Back to Mini-Studio", bg=CARD, fg=TEXT, size_hint_y=None, height=dp(44))
            back.bind(on_release=lambda *_: self.show_studio())
            self.root_box.add_widget(back)

        def _run_sql(self, db_path, sql):
            if not sql:
                return
            try:
                names, rows, changed = pit_forge.query(db_path, sql, writable=True)
                res = pit_forge.format_rows(names, rows) if names else f"Done. Rows changed: {changed}"
                self.popup("SQL Result", res[:1500])
            except Exception as err:
                self.popup("SQL Notice", str(err))

        def _send_http(self, url):
            if not url:
                return
            try:
                self.popup("HTTP Response", pit_forge.send(url)[:1500])
            except Exception as err:
                self.popup("Request Notice", str(err))

        def ext_status(self):
            total = len(pit_forge.load_chapters(venom_path.CHAPTERS))
            lines = [f"Extra chapters loaded: {total - len(venom_path.CHAPTERS)}"]
            if not os.path.isfile(pit_forge.EXT_FILE):
                lines.append("Add chapters_ext.py in KraitPy folder to load more chapters.")
            lines += pit_forge.PROBLEMS
            self.popup("Extensions", "\n\n".join(lines))

    if __name__ == "__main__":
        KraitPyAndroid().run()
except Exception:
    _show_fatal(traceback.format_exc())
