"""
listener.py - always-on, offline speech recognition (Vosk) in a background thread.

Why a background thread?
    The camera loop must keep running ~25 times a second. Listening to the
    microphone is a separate, never-ending job, so it gets its own thread.
    The two talk through a thread-safe Queue: the listener drops messages
    in, the main loop picks them up. Only the main loop touches Jello,
    the camera and the Arduino, so nothing gets changed by two threads at once.

Messages put on the queue:
    ("ready", None)        model loaded, microphone open
    ("partial", "jello")   words heard so far (sentence not finished yet)
    ("final", "jello what time is it")
    ("error", "message")

While Jello is speaking, the microphone input is ignored, so Jello
doesn't hear its own voice and answer itself.
"""

import json
import queue
import threading
import time


class VoiceListener(threading.Thread):
    def __init__(self, model_path, out_queue, speaker, wake_words, samplerate=16000):
        super().__init__(daemon=True)          # daemon = stops automatically when the app quits
        self.model_path = model_path
        self.out = out_queue
        self.speaker = speaker
        self.wake_words = [w.lower() for w in wake_words]
        self.samplerate = samplerate
        self.audio = queue.Queue()
        self.running = True
        self._last_partial = ""

    def _audio_callback(self, indata, frames, time_info, status):
        # Runs on the audio driver's thread: just hand the bytes over, nothing slow here
        self.audio.put(bytes(indata))

    def run(self):
        try:
            import sounddevice as sd
            from vosk import KaldiRecognizer, Model, SetLogLevel
        except ImportError as err:
            self.out.put(("error", f"Voice disabled ({err}). Run: pip install vosk sounddevice"))
            return

        try:
            SetLogLevel(-1)                    # Hide Vosk's very long log output
            model = Model(self.model_path)
        except Exception as err:
            self.out.put(("error", f"Couldn't load the speech model at {self.model_path}: {err}"))
            return

        rec = KaldiRecognizer(model, self.samplerate)
        muted_until = 0.0

        try:
            with sd.RawInputStream(samplerate=self.samplerate, blocksize=4000,
                                   dtype="int16", channels=1, callback=self._audio_callback):
                self.out.put(("ready", None))
                while self.running:
                    try:
                        data = self.audio.get(timeout=0.5)
                    except queue.Empty:
                        continue

                    # Ignore the mic while Jello talks (+ a short tail for room echo)
                    if self.speaker.is_speaking():
                        muted_until = time.monotonic() + 0.4
                    if time.monotonic() < muted_until:
                        rec.Reset()
                        self._last_partial = ""
                        continue

                    if rec.AcceptWaveform(data):
                        text = json.loads(rec.Result()).get("text", "")
                        self._last_partial = ""
                        if text:
                            self.out.put(("final", text))
                    else:
                        partial = json.loads(rec.PartialResult()).get("partial", "")
                        if partial and partial != self._last_partial:
                            self._last_partial = partial
                            if any(w in partial.split() for w in self.wake_words):
                                self.out.put(("partial", partial))
        except Exception as err:
            self.out.put(("error", f"Microphone problem: {err}. Allow Terminal in "
                                   "System Settings > Privacy & Security > Microphone."))

    def stop(self):
        self.running = False
