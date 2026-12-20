"""
serial_link.py - OPTIONAL connection to the Arduino desk display (OLED + LED + buzzer).

If no Arduino is plugged in, this quietly turns itself off and every
method does nothing. The rest of the assistant never has to check.

Message format (one text line per message, ends with "\\n"):
    M:STUDY        mode shown in the OLED header   (or M:HOME)
    S:Watching...  status line                     (max ~20 characters)
    T:12:34        timer
    W:1            warning ON  -> warning icon, LED blinks, buzzer beeps
    W:0            warning OFF
    F:HAPPY        Jello's face (NORMAL, LISTEN, THINK, TALK, HAPPY, CONFUSED, ANGRY, SLEEP)

Why text and not raw bytes? You can type the same lines into the
Arduino Serial Monitor to test the display without Python at all.
"""

import threading
import time

try:
    import serial
    import serial.tools.list_ports
except ImportError:          # pyserial not installed: run without the Arduino
    serial = None

PORT_HINTS = ("usbmodem", "usbserial", "wchusb", "arduino", "ch340", "ttyacm", "ttyusb")


class SerialLink:
    def __init__(self, enabled=True, port=None, baud=115200):
        self.ser = None
        self._last_sent = {}         # Last value per command, so we never repeat ourselves
        self._lock = threading.Lock() # Only one thread writes at a time
        if not enabled or serial is None:
            print("[serial] Arduino link disabled.")
            return

        port = port or self._find_port()
        if port is None:
            print("[serial] No Arduino found - running without the desk display.")
            return
        try:
            self.ser = serial.Serial(port, baud, timeout=0)
            time.sleep(2)            # Opening the port resets the Arduino: let it boot
            print(f"[serial] Connected to Arduino on {port}")
        except serial.SerialException as err:
            print(f"[serial] Couldn't open {port}: {err}")
            print("[serial] Is the Arduino IDE / Serial Monitor open? Quit it (Cmd+Q).")
            self.ser = None

    @staticmethod
    def _find_port():
        for p in serial.tools.list_ports.comports():
            label = f"{p.device} {p.description}".lower()
            if any(h in label for h in PORT_HINTS):
                return p.device
        return None

    @property
    def connected(self):
        return self.ser is not None

    def send(self, command, value):
        """Send e.g. send("T", "12:34") -> "T:12:34\\n". Skips it if nothing changed."""
        if self.ser is None:
            return
        value = str(value)[:20]                      # The OLED line is ~21 characters wide
        with self._lock:
            if self.ser is None or self._last_sent.get(command) == value:
                return
            try:
                self.ser.write(f"{command}:{value}\n".encode("ascii", "replace"))
                self._last_sent[command] = value
            except serial.SerialException as err:    # Cable pulled out mid-session
                print(f"[serial] Lost the Arduino: {err}")
                self.ser = None

    # Hook this object up to the event bus: it then follows the assistant automatically
    def attach(self, bus, timer_event="study.timer"):
        bus.subscribe("mode.changed",          lambda mode: self.send("M", mode))
        bus.subscribe("status",                lambda text: self.send("S", text))
        bus.subscribe(timer_event,             lambda text: self.send("T", text))
        bus.subscribe("face",                  lambda name: self.send("F", name))
        bus.subscribe("study.warning_started", lambda count: self.send("W", 1))
        bus.subscribe("study.warning_ended",   lambda: self.send("W", 0))

    def close(self):
        if self.ser is not None:
            self.send("W", 0)
            self.send("M", "HOME")
            self.send("S", "Assistant off")
            self.send("F", "SLEEP")
            self.ser.close()
