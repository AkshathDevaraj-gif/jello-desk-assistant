/*
  ============================================================
   DESK STATUS DISPLAY - Arduino Uno firmware
  ============================================================
   Shows what the MacBook assistant is doing on a small I2C OLED,
   and drives a warning LED + buzzer.

   The Mac sends one text line per update (115200 baud):
     M:STUDY / M:HOME   mode shown in the header bar
     S:Listening...     status line (up to 21 characters)
     T:12:34            timer
     W:1 / W:0          phone warning on / off

   You can type these lines into the Serial Monitor (Newline ending)
   to test the display without Python.

   Wiring (Uno):
     OLED  VCC -> 5V   (check your module: most accept 3.3-5V)
     OLED  GND -> GND
     OLED  SDA -> A4   (Uno's fixed I2C data pin)
     OLED  SCL -> A5   (Uno's fixed I2C clock pin)
     LED   D2 -> 220 ohm -> LED long leg, short leg -> GND
     Buzzer + -> D7, - -> GND

   Library: install "U8g2" by oliver (Sketch > Include Library >
   Manage Libraries > search U8g2).
  ============================================================
*/

#include <Arduino.h>
#include <Wire.h>
#include <U8g2lib.h>

// ---------- Pick the ONE line that matches your OLED ----------
// The "_1_" versions draw the screen in slices, so they use only
// 128 bytes of the Uno's 2 KB of RAM (a full-screen buffer needs 1 KB).
U8G2_SSD1306_128X64_NONAME_1_HW_I2C oled(U8G2_R0, U8X8_PIN_NONE);     // 0.96" 128x64 (most common)
// U8G2_SH1106_128X64_NONAME_1_HW_I2C oled(U8G2_R0, U8X8_PIN_NONE);   // 1.3" 128x64
// (A 128x32 screen works too, but this layout is designed for 128x64.)

// ---------- Pins ----------
const int LED_PIN    = 2;
const int BUZZER_PIN = 7;

// ---------- Timing ----------
const unsigned long BLINK_MS      = 250;    // Warning icon/LED blink speed
const unsigned long BEEP_EVERY_MS = 2000;   // Beep every 2 s while warning

// ---------- What's on screen ----------
char modeText[8]    = "HOME";
char statusText[22] = "Waiting for Mac";
char timerText[8]   = "--:--";
bool warning = false;

// ---------- Internal state ----------
bool dirty = true;              // Screen needs redrawing?
bool blinkOn = true;
bool beepNow = false;
unsigned long lastBlink = 0, lastBeep = 0;

char lineBuf[32];
byte lineLen = 0;


// Copy text safely: never writes past the end of dst
void copyText(char *dst, size_t size, const char *src) {
  strncpy(dst, src, size - 1);
  dst[size - 1] = '\0';
}

// Handle one complete line like "T:12:34"
void handleLine(char *line) {
  if (strlen(line) < 2 || line[1] != ':') return;   // Not our format: ignore
  char cmd = line[0];
  const char *value = line + 2;

  switch (cmd) {
    case 'M': copyText(modeText, sizeof(modeText), value);     break;
    case 'S': copyText(statusText, sizeof(statusText), value); break;
    case 'T': copyText(timerText, sizeof(timerText), value);   break;
    case 'W': {
      bool on = (value[0] == '1');
      if (on && !warning) beepNow = true;            // Beep immediately when a warning starts
      warning = on;
      if (!on) noTone(BUZZER_PIN);
      break;
    }
    default: return;                                  // Unknown command: ignore
  }
  dirty = true;
}

// A filled triangle with a "!" cut out of it
void drawWarningIcon(int x, int y) {
  oled.drawTriangle(x + 16, y, x, y + 28, x + 32, y + 28);
  oled.setDrawColor(0);                 // Draw in "background" color to cut out the "!"
  oled.drawBox(x + 14, y + 9, 4, 11);
  oled.drawBox(x + 14, y + 22, 4, 4);
  oled.setDrawColor(1);
}

void drawCentered(const char *text, int baselineY) {
  int w = oled.getStrWidth(text);
  oled.drawStr((128 - w) / 2, baselineY, text);
}

// Draw the whole screen (page mode: the do/while runs once per slice)
void drawScreen() {
  oled.firstPage();
  do {
    // Header bar: white box with the mode written in black
    oled.drawBox(0, 0, 128, 14);
    oled.setDrawColor(0);
    oled.setFont(u8g2_font_6x10_tf);
    oled.drawStr(3, 11, modeText);
    oled.setDrawColor(1);

    if (warning) {
      if (blinkOn) drawWarningIcon(4, 20);
      oled.setFont(u8g2_font_helvB12_tr);
      oled.drawStr(44, 34, "PHONE!");
      oled.setFont(u8g2_font_6x10_tf);
      oled.drawStr(44, 48, "Put it away");
      oled.drawStr(92, 62, timerText);
    } else {
      oled.setFont(u8g2_font_6x10_tf);
      drawCentered(statusText, 28);
      oled.setFont(u8g2_font_logisoso18_tn);   // Big digits for the timer
      drawCentered(timerText, 58);
    }
  } while (oled.nextPage());
}

void setup() {
  Serial.begin(115200);                 // Must match SERIAL_BAUD in config.py
  pinMode(LED_PIN, OUTPUT);
  pinMode(BUZZER_PIN, OUTPUT);

  oled.begin();
  oled.setBusClock(400000);             // Fast I2C = quicker redraws
  drawScreen();

  tone(BUZZER_PIN, 1000, 80);           // "I'm alive" beep
  Serial.println("READY");
}

void loop() {
  // 1) Read incoming characters without waiting
  while (Serial.available() > 0) {
    char c = Serial.read();
    if (c == '\n') {
      lineBuf[lineLen] = '\0';
      handleLine(lineBuf);
      lineLen = 0;
    } else if (c != '\r') {
      if (lineLen < sizeof(lineBuf) - 1) lineBuf[lineLen++] = c;
      else lineLen = 0;                 // Too long = garbage: start over
    }
  }

  unsigned long now = millis();

  // 2) Warning effects: blinking icon + LED, repeating beep
  if (warning) {
    if (now - lastBlink >= BLINK_MS) {
      lastBlink = now;
      blinkOn = !blinkOn;
      dirty = true;
    }
    digitalWrite(LED_PIN, blinkOn ? HIGH : LOW);
    if (beepNow || now - lastBeep >= BEEP_EVERY_MS) {
      tone(BUZZER_PIN, 2000, 150);
      lastBeep = now;
      beepNow = false;
    }
  } else {
    blinkOn = true;
    // Steady LED = Study Mode is on; off = Home
    digitalWrite(LED_PIN, strcmp(modeText, "STUDY") == 0 ? HIGH : LOW);
  }

  // 3) Redraw only when something changed
  if (dirty) {
    drawScreen();
    dirty = false;
  }
}
