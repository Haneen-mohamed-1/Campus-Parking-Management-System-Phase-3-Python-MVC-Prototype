"""The View in MVC: it only reads from the keyboard and prints to the screen.

It knows nothing about permits or zones.
"""
import sys


class ConsoleView:
    def __init__(self, input_stream=sys.stdin, output_stream=sys.stdout):
        self._in = input_stream
        self._out = output_stream
        self.input_ended = False  # True when there is no more input (e.g. end of a test script)

    def title(self, text):
        self._out.write(f"\n==== {text} ====\n")

    def line(self, text=""):
        self._out.write(text + "\n")

    def result(self, result):
        mark = "[OK]" if result.ok else "[X]"
        self._out.write(f"  {mark} {result.message}\n")

    def menu(self, heading, options):
        """Options are numbered 1..n, and 0 always means back / sign out."""
        self.title(heading)
        for number, option in enumerate(options, start=1):
            self._out.write(f"  {number}) {option}\n")
        self._out.write("  0) Back / Sign out\n")

    def ask_text(self, prompt):
        self._out.write(prompt + ": ")
        self._out.flush()
        text = self._in.readline()
        if text == "":
            self.input_ended = True
            return ""
        return text.rstrip("\r\n")

    def ask_number(self, prompt):
        """Keeps asking until a whole number is typed."""
        while True:
            text = self.ask_text(prompt)
            if self.input_ended:
                return 0  # no more input: behave like "0 = back"
            try:
                return int(text.strip())
            except ValueError:
                self._out.write("  Please type a whole number.\n")

    def ask_yes_no(self, prompt):
        return self.ask_text(prompt + " (y/n)").strip().lower() in ("y", "yes")
