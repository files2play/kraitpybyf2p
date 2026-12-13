import sys
import threading
import builtins
from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.textinput import TextInput
from kivy.uix.button import Button
from kivy.clock import Clock

class KraitTerminal(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(orientation='vertical', **kwargs)
        self.console = TextInput(
            readonly=True,
            background_color=(0.08, 0.10, 0.12, 1),
            foreground_color=(0.90, 0.96, 1.0, 1),
            font_size='14sp'
        )
        self.add_widget(self.console)
        
        input_bar = BoxLayout(size_hint_y=None, height='48dp')
        self.cmd_input = TextInput(multiline=False, hint_text='Type here & tap Send...')
        self.cmd_input.bind(on_text_validate=self.send_input)
        send_btn = Button(text='Send', size_hint_x=None, width='90dp')
        send_btn.bind(on_press=self.send_input)
        
        input_bar.add_widget(self.cmd_input)
        input_bar.add_widget(send_btn)
        self.add_widget(input_bar)
        
        self.input_buffer = []
        self.input_event = threading.Event()
        threading.Thread(target=self.run_krait, daemon=True).start()

    def write_out(self, text):
        Clock.schedule_once(lambda dt: self._append_text(text))

    def _append_text(self, text):
        self.console.text += text

    def read_in(self, prompt=""):
        if prompt:
            self.write_out(str(prompt))
        self.input_event.clear()
        self.input_event.wait()
        return self.input_buffer.pop(0) if self.input_buffer else ""

    def send_input(self, instance):
        val = self.cmd_input.text
        self.cmd_input.text = ""
        self.write_out(val + "\n")
        self.input_buffer.append(val)
        self.input_event.set()

    def run_krait(self):
        class RedirectOut:
            def __init__(self, cb): self.cb = cb
            def write(self, s): self.cb(s)
            def flush(self): pass

        sys.stdout = RedirectOut(self.write_out)
        sys.stderr = RedirectOut(self.write_out)
        builtins.input = self.read_in
        try:
            import krait
            if hasattr(krait, 'main'):
                krait.main()
        except Exception as e:
            self.write_out(f"\n[Notice]: {e}\n")

class KraitPyApp(App):
    def build(self):
        self.title = "KraitPy"
        return KraitTerminal()

if __name__ == '__main__':
    KraitPyApp().run()
  
