# Jello 🟦 — my desk assistant

Jello is a desk assistant I built that lives on my MacBook and a little OLED screen on my desk. You talk to it, it talks back, it has actual facial expressions, and if I pick up my phone while I'm supposed to be studying it calls me out.

Everything runs locally on my Mac and an ESP8266. No internet, no cloud, no API keys.

## What it can do

**Voice** (just start with "Jello")
- "Jello, what time is it?" / "what's the date?"
- "Jello, set a timer for 10 minutes" / "how much time is left?"
- "Jello, remind me to stretch in 20 minutes"
- "Jello, remind me at 7 pm to call mom"
- "Jello, what are my reminders?"
- "Jello, start study mode" / "stop study mode"
- "Jello, tell me a joke" / "tell me a fact"
- "Jello, help" or "Jello, open hand commands" → pulls up a guide for new users

**Hand gestures** (hold it for a second)
- ☝️ 1 finger → tells the time
- ✌️ 2 fingers → Study Mode on/off
- 🤟 3 fingers → 25 minute focus timer
- ✋ open hand → stop talking

**Study Mode**
The webcam looks for a phone. If it sees one for a bunch of frames in a row, Jello gets angry (on screen and on the OLED), says something, and the LED starts blinking. One random false detection won't set it off.

**Faces**
The OLED shows Jello's eyes and they react to what's happening: normal (it blinks on its own), listening, thinking, talking, happy, confused, angry, and sleeping.

## How it works

```
Microphone → speech recognition (Vosk, offline) ─┐
Camera → phone detector → Study Mode rules ──────┼→ Jello's brain → voice (Mac text-to-speech)
Camera → hand tracking → finger gestures ────────┤                → OLED face (ESP8266 over USB)
Timers + reminders ──────────────────────────────┘
```

The main idea is an **event bus**. None of the parts know about each other: the phone detector doesn't know the OLED exists, the voice part doesn't know about the camera. They just send and listen for events like `study.warning_started` or `face`. That means I can add new features without breaking the old ones, and the Arduino is fully optional (it just turns itself off if it's not plugged in).

The listening runs in a background thread so the camera never freezes, and Jello ignores the mic while it's talking so it doesn't answer itself.

## Hardware

- MacBook (webcam + mic + speakers)
- ESP8266 (NodeMCU) on a Moonpreneur IoT dev board
- 0.96" I2C OLED (SSD1306, address 0x3C, SDA = GPIO4, SCL = GPIO5)
- The ESP's built-in LED for warnings

The OLED gets simple text commands over USB serial, so you can test it straight from the Arduino Serial Monitor:

| Command | What it does |
|---|---|
| `F:HAPPY` | face: NORMAL, LISTEN, THINK, TALK, HAPPY, CONFUSED, ANGRY, SLEEP |
| `M:STUDY` / `M:HOME` | mode |
| `T:12:34` | timer / clock |
| `S:Listening...` | status line |
| `W:1` / `W:0` | phone warning on / off |

## Project layout

```
jello.py                  start here: runs the whole assistant
run_study_check.py        just the phone detection part (Step 1)
config.py                 every setting (wake words, voice, thresholds)
assistant/
  events.py               the event bus
  brain/                  commands, timers/reminders, Jello's personality
  voice/                  speech recognition + text-to-speech
  vision/                 camera, phone detector, gestures
  study/                  Study Mode rules
  hardware/               USB serial link to the ESP8266
  ui/                     help screen
firmware/
  jello_face_esp8266/     the animated face (use this one)
  desk_status_esp8266/    simpler text-only display
  desk_status/            Arduino Uno version
  i2c_scanner/            finds your OLED's address
tests/                    tests for the brain and Study Mode (no camera or mic needed)
```

## Setup (Mac)

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

Then download the models (see `models/README.md`), upload `firmware/jello_face_esp8266` to the ESP8266 (needs the U8g2 library), and run:

```bash
python -m tests.test_jello      # brain tests
python jello.py                 # start Jello
```

Keys in the camera window: `q` quit, `h` help, `s` Study Mode.

Tip: if Jello doesn't wake up, check what the terminal says it heard and add that word to `WAKE_WORDS` in `config.py` (mine kept hearing "gallo").

## Stuff I learned building this

- Only one program can use a serial port at a time (the Arduino Serial Monitor blocking my uploads got me a few times)
- Hysteresis: using different thresholds to start and stop something so it doesn't flicker
- Why you keep logic separate from hardware: the brain has no camera or mic code, so I can test it with fake input
- Threads and queues so the mic and camera can run at the same time
- Debugging a loose I2C connection with a scanner sketch and a multimeter

## What's next

- [ ] Home / Study dashboard on screen
- [ ] Save reminders + study stats so they survive a restart
- [ ] Hook up an AI model so Jello can answer any question
- [ ] Demo video

Built with help from Claude (Anthropic) as a coding mentor.
