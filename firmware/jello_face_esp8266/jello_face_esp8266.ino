/*
  ============================================================
   JELLO FACE - animated desk display (ESP8266 + Moonpreneur IoT board OLED)
  ============================================================
   The Mac sends one text line per update (115200 baud):
     F:NORMAL  F:LISTEN  F:THINK  F:TALK  F:HAPPY  F:CONFUSED  F:ANGRY  F:SLEEP
     M:STUDY / M:HOME     mode (top-left)
     T:12:34              timer or clock (top-right)
     S:Listening...       status line (bottom)
     W:1 / W:0            phone warning (angry face + blinking LED)

   Screen layout (128 x 64 pixels):
     y 0-9    mode (left) and timer (right), small text
     y 12-52  Jello's eyes (+ mouth when talking)
     y 54-63  status line

   Hardware: OLED SDA = GPIO4, SCL = GPIO5 (board's OLED switches ON),
             warning LED = the ESP's blue LED (GPIO2, active LOW).
   Library:  U8g2 by oliver.   Board: NodeMCU 1.0 (ESP-12E Module).
  ============================================================
*/

#include <Arduino.h>
#include <Wire.h>
#include <U8g2lib.h>

U8G2_SSD1306_128X64_NONAME_F_HW_I2C oled(U8G2_R0, U8X8_PIN_NONE, /*clock=*/5, /*data=*/4);
// If the image looks shifted/garbled, use this line instead:
// U8G2_SH1106_128X64_NONAME_F_HW_I2C oled(U8G2_R0, U8X8_PIN_NONE, 5, 4);

const int  LED_PIN = LED_BUILTIN;
const bool LED_ACTIVE_LOW = true;

// ---------- Faces ----------
enum Face { NORMAL, LISTEN, THINK, TALK, HAPPY, CONFUSED, ANGRY, SLEEP };
Face face = NORMAL;

// ---------- Text on screen ----------
char modeText[8]    = "HOME";
char timerText[8]   = "";
char statusText[22] = "Waiting for Mac";
bool warning = false;

// ---------- Animation ----------
const unsigned long FRAME_MS = 50;        // Redraw ~20 times per second
unsigned long lastFrame = 0;
unsigned long nextBlink = 3000;           // When the next automatic blink starts
const int EYE_W = 28, EYE_H = 26;
const int LEFT_X = 26, RIGHT_X = 74, EYE_Y = 14;   // Top-left corner of each eye

char lineBuf[32];
byte lineLen = 0;


void setLed(bool on) { digitalWrite(LED_PIN, (on != LED_ACTIVE_LOW) ? HIGH : LOW); }

void copyText(char *dst, size_t size, const char *src) {
  strncpy(dst, src, size - 1);
  dst[size - 1] = '\0';
}

Face faceFromName(const char *name) {
  if (!strcmp(name, "LISTEN"))   return LISTEN;
  if (!strcmp(name, "THINK"))    return THINK;
  if (!strcmp(name, "TALK"))     return TALK;
  if (!strcmp(name, "HAPPY"))    return HAPPY;
  if (!strcmp(name, "CONFUSED")) return CONFUSED;
  if (!strcmp(name, "ANGRY"))    return ANGRY;
  if (!strcmp(name, "SLEEP"))    return SLEEP;
  return NORMAL;
}

void handleLine(char *line) {
  if (strlen(line) < 2 || line[1] != ':') return;
  const char *value = line + 2;
  switch (line[0]) {
    case 'F': face = faceFromName(value);                         break;
    case 'M': copyText(modeText, sizeof(modeText), value);        break;
    case 'T': copyText(timerText, sizeof(timerText), value);      break;
    case 'S': copyText(statusText, sizeof(statusText), value);    break;
    case 'W': warning = (value[0] == '1');                        break;
  }
}

// ================= Eye drawing =================
// One plain rounded eye. (x, y) = top-left corner.
void eye(int x, int y, int w, int h) {
  int r = min(8, min(w, h) / 2 - 1);
  if (r < 1) oled.drawBox(x, y, w, h);
  else       oled.drawRBox(x, y, w, h, r);
}

// Cut a triangle out of an eye (draw in black) to make eyebrows/eyelids
void cut(int x0, int y0, int x1, int y1, int x2, int y2) {
  oled.setDrawColor(0);
  oled.drawTriangle(x0, y0, x1, y1, x2, y2);
  oled.setDrawColor(1);
}

void drawFace(unsigned long now) {
  Face f = warning ? ANGRY : face;     // A phone warning always shows the angry face

  // Automatic blinking for calm faces: eyes close for 120 ms every 3-5 s
  bool blinking = false;
  if (f == NORMAL || f == LISTEN || f == TALK) {
    if (now >= nextBlink) blinking = true;
    if (now >= nextBlink + 120) nextBlink = now + 3000 + random(2000);
  }

  int lx = LEFT_X, rx = RIGHT_X, y = EYE_Y, w = EYE_W, h = EYE_H;

  if (blinking) {                                    // Closed eyes = thin lines
    eye(lx, y + h / 2 - 2, w, 4);
    eye(rx, y + h / 2 - 2, w, 4);
    return;
  }

  switch (f) {
    case NORMAL:
      eye(lx, y, w, h);  eye(rx, y, w, h);
      break;

    case LISTEN: {                                   // Big, alert eyes that gently "pulse"
      int grow = (now / 300) % 2 ? 2 : 0;
      eye(lx - 2 - grow, y - 3 - grow, w + 4 + 2 * grow, h + 6 + 2 * grow);
      eye(rx - 2 - grow, y - 3 - grow, w + 4 + 2 * grow, h + 6 + 2 * grow);
      break;
    }

    case THINK: {                                    // Smaller eyes, looking up and to the side
      int drift = (now / 400) % 2 ? 2 : 0;
      eye(lx + 6 + drift, y - 2, w - 6, h - 8);
      eye(rx + 6 + drift, y - 2, w - 6, h - 8);
      break;
    }

    case TALK: {                                     // Normal eyes + a mouth that opens and closes
      eye(lx, y, w, h - 6);  eye(rx, y, w, h - 6);
      int open = 2 + (int)((now / 90) % 4) * 2;      // 2, 4, 6, 8 pixels tall
      oled.drawRBox(56, 44 - open / 2, 16, open, open > 3 ? 2 : 0);
      break;
    }

    case HAPPY:                                      // "^ ^" : a disc with its bottom cut away
      oled.drawDisc(lx + w / 2, y + 16, 14);
      oled.drawDisc(rx + w / 2, y + 16, 14);
      oled.setDrawColor(0);
      oled.drawDisc(lx + w / 2, y + 24, 14);
      oled.drawDisc(rx + w / 2, y + 24, 14);
      oled.setDrawColor(1);
      break;

    case CONFUSED:                                   // One normal eye, one squinting eye
      eye(lx, y, w, h);
      eye(rx + 2, y + 9, w - 4, 8);
      break;

    case ANGRY:                                      // Eyebrows slanting down toward the middle
      eye(lx, y, w, h);  eye(rx, y, w, h);
      cut(lx, y - 1, lx + w + 1, y - 1, lx + w + 1, y + 12);    // Left eye: inner corner
      cut(rx - 1, y - 1, rx + w, y - 1, rx - 1, y + 12);         // Right eye: inner corner
      break;

    case SLEEP:                                      // Closed eyes + floating "z"
      eye(lx, y + h / 2, w, 3);  eye(rx, y + h / 2, w, 3);
      oled.setFont(u8g2_font_6x10_tf);
      oled.drawStr(108, 20 - (int)((now / 500) % 3) * 3, "z");
      break;
  }
}

void drawScreen(unsigned long now) {
  oled.clearBuffer();

  // Top row: mode (left), timer (right)
  oled.setFont(u8g2_font_5x8_tf);
  oled.drawStr(0, 8, modeText);
  oled.drawStr(128 - oled.getStrWidth(timerText), 8, timerText);

  drawFace(now);

  // Bottom row: status, or a blinking warning
  oled.setFont(u8g2_font_6x10_tf);
  const char *bottom = statusText;
  if (warning) bottom = ((now / 400) % 2) ? "PHONE! Put it away" : "";
  oled.drawStr((128 - oled.getStrWidth(bottom)) / 2, 63, bottom);

  oled.sendBuffer();
}

void setup() {
  Serial.begin(115200);
  pinMode(LED_PIN, OUTPUT);
  setLed(false);
  randomSeed(analogRead(A0));        // Random blink timing
  oled.begin();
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
      else lineLen = 0;
    }
  }

  unsigned long now = millis();

  // 2) LED: blinks during a warning, steady in Study Mode, off at Home
  if (warning) setLed((now / 250) % 2);
  else         setLed(strcmp(modeText, "STUDY") == 0);

  // 3) Animate the face
  if (now - lastFrame >= FRAME_MS) {
    lastFrame = now;
    drawScreen(now);
  }
}
