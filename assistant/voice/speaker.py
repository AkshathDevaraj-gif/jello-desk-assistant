"""
speaker.py - Jello's voice, using the Mac's built-in text-to-speech ("say" command).

Speaking runs as a separate process (Popen), so the camera and the
rest of the app keep running while Jello talks.

Pick Jello's voice in config.py. To hear every voice your Mac has:
    say -v '?'
and try one:
    say -v Samantha "Hi, I'm Jello"
"""

import subprocess


class Speaker:
    def __init__(self, voice=None, rate=190, enabled=True):
        self.enabled = enabled
        self.rate = rate
        self.proc = None
        self.voice = voice if voice and self._voice_exists(voice) else None
        if voice and self.voice is None:
            print(f"[voice] Voice '{voice}' isn't installed - using the Mac's default voice.")

    @staticmethod
    def _voice_exists(name):
        try:
            out = subprocess.run(["say", "-v", "?"], capture_output=True, text=True, timeout=5)
            return any(line.split()[0].lower() == name.lower()
                       for line in out.stdout.splitlines() if line.strip())
        except Exception:
            return False

    def say(self, text):
        if not self.enabled:
            return
        self.stop()                                   # Never talk over ourselves
        cmd = ["say", "-r", str(self.rate)]
        if self.voice:
            cmd += ["-v", self.voice]
        self.proc = subprocess.Popen(cmd + [text])

    def is_speaking(self):
        return self.proc is not None and self.proc.poll() is None   # poll() None = still running

    def stop(self):
        if self.is_speaking():
            self.proc.terminate()
