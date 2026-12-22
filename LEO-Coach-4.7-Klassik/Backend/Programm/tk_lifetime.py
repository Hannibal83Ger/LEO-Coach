"""Callbacks owned by a single widget; never pass the widget to a worker."""
import threading
import tkinter as tk

class Lifetime:
    def __init__(self, owner):
        self.owner = owner
        self.cancelled = threading.Event()
        self._jobs = set()
        owner.bind("<Destroy>", self._destroy, add="+")

    def after(self, delay, callback):
        if self.cancelled.is_set():
            return None
        def run():
            self._jobs.discard(job)
            if not self.cancelled.is_set():
                callback()
        job = self.owner.after_idle(run) if delay is None else self.owner.after(delay, run)
        self._jobs.add(job)
        return job

    def cancel(self, job):
        if job in self._jobs:
            self._jobs.remove(job)
            try:
                self.owner.after_cancel(job)
            except tk.TclError:
                pass

    def close(self):
        self.cancelled.set()
        for job in tuple(self._jobs):
            self.cancel(job)

    def _destroy(self, event):
        if event.widget is self.owner:
            self.close()
