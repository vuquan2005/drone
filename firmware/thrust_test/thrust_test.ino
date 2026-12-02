#include <Arduino.h>
#include <HX711.h>
#include <Servo.h>

// Arduino Uno/Nano AVR. Nối GND Arduino, HX711 và ESC với nhau.
// ESC dùng xung RC 50 Hz. Kiểm tra ngưỡng dừng và dải xung của ESC.
constexpr uint8_t kHxDtPin = 2;
constexpr uint8_t kHxSckPin = 3;
constexpr uint8_t kEscPin = 9;
constexpr int kStopUs = 1000;
constexpr int kFirstSweepUs = 1100;
constexpr int kLastSweepUs = 1900;
constexpr int kStepUs = 100;
constexpr unsigned long kArmMs = 3000;
constexpr unsigned long kMeasureMs = 1500;
constexpr unsigned long kHxTimeoutMs = 1000;
constexpr uint8_t kTareSamples = 16;

// Đặt tải chuẩn theo hướng lực đẩy, lấy (raw - tare_raw) / lực chuẩn (N).
// Hệ số có thể âm tùy chiều lắp load cell. Giá trị 0 bỏ trống cột force_N.
constexpr float kCountsPerNewton = 0.0f;

HX711 loadCell;
Servo esc;
int pulseUs = kStopUs;
unsigned long startupMs;
unsigned long stepStartedMs;
unsigned long lastSampleMs;
long tareSum;
long tareRaw;
uint8_t tareRemaining;
bool hasTare;

void setEscPulse(int targetUs) {
  const bool changed = pulseUs != targetUs;
  pulseUs = targetUs;
  esc.writeMicroseconds(pulseUs);
  if (changed) {
    Serial.print(F("# PWM us = "));
    Serial.println(pulseUs);
  }
}

void startStep(int targetUs, unsigned long now) {
  stepStartedMs = now;
  setEscPulse(targetUs);
}

void setup() {
  digitalWrite(kEscPin, LOW);
  pinMode(kEscPin, OUTPUT);
  // Nạp xung dừng trước khi thư viện Servo bắt đầu phát xung.
  setEscPulse(kStopUs);
  esc.attach(kEscPin);
  startupMs = millis();
  lastSampleMs = startupMs;
  tareRemaining = kTareSamples;
  // Kênh A, gain 128. Tốc độ do chân RATE của HX711 quyết định.
  loadCell.begin(kHxDtPin, kHxSckPin, 128);
  Serial.begin(115200);
  Serial.println(F("# s: sweep, 0/x: stop, t: tare (idle)"));
  Serial.println(F("time_ms,pwm_us,raw,tare_raw,force_N"));
}

void loop() {
  const unsigned long now = millis();
  if (now - lastSampleMs >= kHxTimeoutMs) {
    if (pulseUs != kStopUs) {
      setEscPulse(kStopUs);
      Serial.println(F("# HX711 timeout"));
    }
    hasTare = false;
    tareRemaining = 0;
  }
  if (pulseUs != kStopUs && now - stepStartedMs >= kMeasureMs) {
    if (pulseUs + kStepUs <= kLastSweepUs) {
      startStep(pulseUs + kStepUs, now);
    } else {
      setEscPulse(kStopUs);
      Serial.println(F("# Measurement complete"));
    }
  }

  while (Serial.available() > 0) {
    const int command = Serial.read();
    if (command == '0' || command == 'x') {
      if (pulseUs != kStopUs) {
        setEscPulse(kStopUs);
        Serial.println(F("# Stopped"));
      }
    } else if (command == 't' && pulseUs == kStopUs) {
      hasTare = false;
      tareSum = 0;
      tareRemaining = kTareSamples;
      lastSampleMs = now;
    } else if (command == 's' && pulseUs == kStopUs && hasTare &&
               now - startupMs >= kArmMs) {
      startStep(kFirstSweepUs, now);
    }
  }

  if (!loadCell.is_ready()) {
    return;
  }
  const long raw = loadCell.read();
  lastSampleMs = now;
  if (tareRemaining > 0) {
    tareSum += raw;
    if (--tareRemaining == 0) {
      tareRaw = tareSum / kTareSamples;
      hasTare = true;
      Serial.println(F("# Tare complete"));
    }
    return;
  }
  Serial.print(now);
  Serial.print(',');
  Serial.print(pulseUs);
  Serial.print(',');
  Serial.print(raw);
  Serial.print(',');
  if (hasTare) {
    Serial.print(tareRaw);
  }
  Serial.print(',');
  if (hasTare && kCountsPerNewton != 0.0f) {
    Serial.print((raw - tareRaw) / kCountsPerNewton, 4);
  }
  Serial.println();
}
