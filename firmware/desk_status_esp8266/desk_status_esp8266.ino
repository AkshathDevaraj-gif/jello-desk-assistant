/*
  ============================================================
   DESK STATUS DISPLAY - ESP8266 on the Moonpreneur IoT board
  ============================================================
   Same commands as the Uno version, so the Python side is unchanged.
   The Mac sends one text line per update (115200 baud, over the ESP's USB):
     M:STUDY / M:HOME   mode shown in the header bar
     S:Listening...     status line (up to 21 characters)
     T:12:34            timer
     W:1 / W:0          phone warning on / off

   Hardware (already wired on the board):
     OLED SDA -> GPIO4 (D2), OLED SCL -> GPIO5 (D1), address 0x3C
     Both "OLED SWITCHES" must be on the position that connects the OLED
     Warning LED -> the ESP's built-in blue LED (GPIO2, active LOW)
     Buzzer: none on this board (set BUZZER_PIN to a pin to add one)

   Library: "U8g2" by oliver (Library Manager).
   Board:   Tools > Board > esp8266 > NodeMCU 1.0 (ESP-12E Module)
   If upload fails: take the ESP off the board, upload, put it back.
  ============================================================
*/

#include <Arduino.h>
#include <Wire.h>
#include <U8g2lib.h>

// Full-buffer mode (_F_): the ESP has plenty of RAM, so draw the whole
// screen in memory, then send it in one go (smoother than page mode).
// GPIO5 = SCL, GPIO4 = SDA (the ESP8266's default I2C pins).
U8G2_SSD1306_128X64_NONAME_F_HW_I2C oled(U8G2_R0, U8X8_PIN_NONE, /*clock=*/5, /*data=*/4);
// If the image looks shifted or garbled, try the SH1106 driver instead:
// U8G2_SH1106_128X64_NONAME_F_HW_I2C oled(U8G2_R0, U8X8_PIN_NONE, 5, 4);

// ---------- Pins ----------
const int LED_PIN    = LED_BUILTIN;   // GPIO2, blue LED on the ESP
const bool LED_ACTIVE_LOW = true;     // This LED turns ON when the pin is LOW
const int BUZZER_PIN = -1;            // -1 = no buzzer

// ---------- Timing ----------
const unsigned long BLINK_MS      = 250;
const unsigned long BEEP_EVERY_MS = 2000;

// ---------- What's on screen ----------
char modeText[8]    = "HOME";
char statusText[22] = "Waiting for Mac";
char timerText[8]   = "--:--";
bool warning = false;

// ---------- Internal state ----------
bool dirty = true;
bool blinkOn = true;
bool beepNow = false;
unsigned long lastBlink = 0, lastBeep = 0;
char lineBuf[32];
byte lineLen = 0;


void setLed(bool on) {
  digitalWrite(LED_PIN, (on != LED_ACTIVE_LOW) ? HIGH : LOW);
}

void copyText(char *dst, size_t size, const char *src) {
  strncpy(dst, src, size - 1);
  dst[size - 1] = '\0';
}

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
      if (on && !warning) beepNow = true;
      warning = on;
      if (!on && BUZZER_PIN >= 0) noTone(BUZZER_PIN);
      break;
    }
    default: return;
  }
  dirty = true;
}

void drawWarningIcon(int x, int y) {
  oled.drawTriangle(x + 16, y, x, y + 28, x + 32, y + 28);
  oled.setDrawColor(0);                 // Cut the "!" out of the triangle
  oled.drawBox(x + 14, y + 9, 4, 11);
  oled.drawBox(x + 14, y + 22, 4, 4);
  oled.setDrawColor(1);
}

void drawCentered(const char *text, int baselineY) {
  int w = oled.getStrWidth(text);
  oled.drawStr((128 - w) / 2, baselineY, text);
}

void drawScreen() {
  oled.clearBuffer();

  // Header bar: white box, mode in black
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
    oled.setFont(u8g2_font_logisoso18_tn);
    drawCentered(timerText, 58);
  }

  oled.sendBuffer();                    // Push the finished image to the screen
}

void setup() {
  Serial.begin(115200);                 // Must match SERIAL_BAUD in config.py
  pinMode(LED_PIN, OUTPUT);
  setLed(false);
  if (BUZZER_PIN >= 0) pinMode(BUZZER_PIN, OUTPUT);

  oled.begin();
  drawScreen();
  Serial.println();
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
      else lineLen = 0;                 // Too long = garbage
    }
  }

  unsigned long now = millis();

  // 2) Warning effects
  if (warning) {
    if (now - lastBlink >= BLINK_MS) {
      lastBlink = now;
      blinkOn = !blinkOn;
      dirty = true;
    }
    setLed(blinkOn);
    if (BUZZER_PIN >= 0 && (beepNow || now - lastBeep >= BEEP_EVERY_MS)) {
      tone(BUZZER_PIN, 2000, 150);
      lastBeep = now;
      beepNow = false;
    }
  } else {
    blinkOn = true;
    setLed(strcmp(modeText, "STUDY") == 0);   // Steady LED = Study Mode on
  }

  // 3) Redraw only when something changed
  if (dirty) {
    drawScreen();
    dirty = false;
  }
}
