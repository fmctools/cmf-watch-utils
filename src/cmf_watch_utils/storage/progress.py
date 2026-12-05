import math
import shutil
import sys
import threading
import time


def size(value):
    for unit in ("B", "KiB", "MiB", "GiB"):
        if value < 1024 or unit == "GiB":
            return f"{value:.1f} {unit}" if unit != "B" else f"{value:.0f} B"
        value /= 1024


def duration(seconds):
    seconds = max(0, math.ceil(seconds))
    if seconds >= 3600:
        return f"{seconds // 3600}h{seconds % 3600 // 60:02d}m"
    if seconds >= 60:
        return f"{seconds // 60}m{seconds % 60:02d}s"
    return f"{seconds}s"


class Progress:
    def __init__(self, mode="auto", stream=None, clock=time.monotonic):
        self.stream = stream if stream is not None else sys.stderr
        self.mode = ("terminal" if self.stream.isatty() else "plain") if mode == "auto" else mode
        self.clock = clock
        self.lock = threading.RLock()
        self.stop = threading.Event()
        self.thread = None
        self.label = ""
        self.context = ""
        self.counts = None
        self.retries = 0
        self.last = -float("inf")
        self.width = 0
        self.paused = False
        self.tick = 0

    def __enter__(self):
        if self.mode != "off":
            self.thread = threading.Thread(target=self._ticker, daemon=True)
            self.thread.start()
        return self

    def __exit__(self, kind, error, traceback):
        self.stop.set()
        if self.thread is not None:
            self.thread.join(timeout=1)
        with self.lock:
            self._clear()

    def _write(self, value):
        try:
            self.stream.write(value)
            self.stream.flush()
        except (OSError, UnicodeError):
            self.mode = "off"
            self.stop.set()

    def _clear(self):
        if self.width:
            self._write("\r" + " " * self.width + "\r")
            self.width = 0

    def phase(self, label):
        with self.lock:
            self.label = label
            self.counts = None
            self._render(force=True)

    def begin(self, region, total, saved, limit=None, page_bytes=2048):
        with self.lock:
            self.label = f"{region.upper()} capture"
            self.counts = {"total": total, "initial": saved, "saved": saved,
                           "goal": min(total, saved + limit) if limit is not None else total,
                           "bounded": limit is not None, "pageBytes": page_bytes,
                           "started": self.clock()}
            self._render(force=True)

    def advance(self, saved):
        with self.lock:
            if self.counts is not None:
                self.counts["saved"] = saved
                self._render()

    def message(self, text):
        with self.lock:
            self._clear()
            self._write(text + "\n")

    def finish(self, text):
        with self.lock:
            self.label = ""
            self.counts = None
            self.message(text)

    def warning(self, text):
        with self.lock:
            self.retries += 1
            self.message(text)
            self._render(force=True)

    def prompt(self, text, read=None):
        with self.lock:
            self.paused = True
            self._clear()
            self._write(text + " ")
        try:
            return (read or input)().strip()
        except EOFError:
            raise ValueError("Input ended. Run in a terminal, or use --no-input with explicit options.") from None
        finally:
            with self.lock:
                self.paused = False

    def snapshot(self):
        with self.lock:
            if self.counts is None:
                return None
            state = dict(self.counts)
            elapsed = max(0, self.clock() - state["started"])
            added = state["saved"] - state["initial"]
            rate = added * state["pageBytes"] / elapsed if elapsed > 0 else 0
            remaining = max(0, state["goal"] - state["saved"])
            eta = remaining * state["pageBytes"] / rate if rate and added >= 2 else None
            return {**state, "elapsed": elapsed, "rate": rate, "eta": eta}

    def line(self, columns=140):
        prefix = f"[{self.context}] " if self.context else ""
        state = self.snapshot()
        if state is None:
            return f"{prefix}{'|/-+'[self.tick % 4]} {self.label}"
        percent = state["saved"] / state["total"] if state["total"] else 0
        bar_width = 18 if columns >= 120 else 10
        filled = min(bar_width, int(percent * bar_width))
        bar = "#" * filled + "-" * (bar_width - filled)
        done = size(state["saved"] * state["pageBytes"])
        total = size(state["total"] * state["pageBytes"])
        eta = duration(state["eta"]) if state["eta"] is not None else "estimating"
        eta_label = "ETA this run" if state["bounded"] else "ETA capture"
        rate = size(state["rate"]) + "/s" if state["rate"] else "waiting for data"
        if columns < 100:
            text = f"{prefix}{self.label.split()[0]} [{bar}] {percent:.1%} | {rate} | ETA {eta}"
        else:
            text = f"{prefix}{self.label} [{bar}] {percent:5.1%} | {done}/{total} | {rate} | {eta_label} {eta} | elapsed {duration(state['elapsed'])}"
        if state["bounded"]:
            text += f" | run {state['saved'] - state['initial']}/{state['goal'] - state['initial']} pages"
        if self.retries:
            text += f" | retries {self.retries}"
        return text

    def _render(self, force=False):
        if self.mode == "off" or self.paused or not self.label:
            return
        now = self.clock()
        if not force and now - self.last < (.2 if self.mode == "terminal" else 10):
            return
        self.last = now
        self.tick += 1
        if self.mode == "terminal":
            columns = max(1, shutil.get_terminal_size(fallback=(100, 24)).columns - 1)
            text = self.line(columns)
            if len(text) > columns:
                text = text[:max(0, columns - 3)] + "." * min(columns, 3)
            self._clear()
            self._write("\r" + text)
            self.width = len(text)
        else:
            self._write(self.line() + "\n")

    def _ticker(self):
        while not self.stop.wait(.2):
            with self.lock:
                self._render()
