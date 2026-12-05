// final-q microcontroller side (STM32): just the 8x13 LED matrix for now.
// The Linux side (python/main.py) calls "draw" with an 8x13 frame
// (104 row-major brightness bytes, 0-7) and the sketch keeps displaying it.
//
// Later stages add more Bridge.provide() handlers here (e.g. a servo "head"
// for the point-at skill) -- same pattern as the MQTT Minifig Car sketch.

#include <Arduino_RouterBridge.h>
#include <Arduino_LED_Matrix.h>
#include <vector>

Arduino_LED_Matrix matrix;

const uint8_t FRAME_ROWS = 8;
const uint8_t FRAME_COLS = 13;
const uint8_t FRAME_SIZE = FRAME_ROWS * FRAME_COLS;
uint8_t frame[FRAME_SIZE] = {0};

// Called from Python with a new 8x13 frame (row-major brightness 0-7).
void draw(std::vector<uint8_t> newFrame) {
  size_t len = min(newFrame.size(), (size_t)FRAME_SIZE);
  memcpy(frame, newFrame.data(), len);
}

void setup() {
  matrix.begin();
  matrix.setGrayscaleBits(3);
  matrix.clear();

  Bridge.begin();
  Bridge.provide("draw", draw);
}

void loop() {
  matrix.draw(frame);
  delay(10);
}
