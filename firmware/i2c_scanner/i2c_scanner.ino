/*
  I2C SCANNER - finds out what's connected to A4 (SDA) / A5 (SCL).

  Open the Serial Monitor at 115200 baud.
    0x3C or 0x3D  -> an OLED (SSD1306 or SH1106) is wired correctly
    nothing found -> check VCC/GND and that SDA/SCL aren't swapped
*/

#include <Wire.h>

void setup() {
  Serial.begin(115200);
  Wire.begin();
  delay(500);
  Serial.println("Scanning I2C bus...");

  int found = 0;
  for (byte address = 1; address < 127; address++) {
    Wire.beginTransmission(address);
    if (Wire.endTransmission() == 0) {          // 0 = a device answered
      Serial.print("Found device at 0x");
      if (address < 16) Serial.print('0');
      Serial.println(address, HEX);
      found++;
    }
  }
  Serial.println(found ? "Done." : "No devices found. Check wiring.");
}

void loop() {}
