// D2 Head Unit: ESP32 8-channel relay board firmware
//
// Lets the head unit switch the relay board's relays over USB. Load it once
// with the Arduino IDE (board: "ESP32 Dev Module"), then plug the board's USB
// into the head unit. See docs/SWITCHES.md for wiring.
//
// Safety:
//  - Every relay starts OFF when the board powers up.
//  - If the head unit stops talking for 10 seconds (crashed, asleep, cable
//    unplugged), every relay turns OFF.
//  - These small relays only switch the COILS of proper automotive relays.
//    Never run lights or motors straight through them, and never connect
//    headlights, brake lights or turn signals to this board.
//
// Commands (one per line, 115200 baud):
//   HELLO          -> D2RELAY 1 <channels>
//   SET <ch> <0|1> -> OK <ch> <0|1>      (channels are numbered 1-8)
//   ALLOFF         -> OK
//   PING           -> OK

// Relay pins for the common "ESP32-32E 8-channel relay" boards. If your board
// is different, check its listing or the labels printed next to each relay.
const int RELAY_PINS[] = {32, 33, 25, 26, 27, 14, 12, 13};
const int CHANNELS = sizeof(RELAY_PINS) / sizeof(RELAY_PINS[0]);
const bool RELAY_ON_LEVEL = HIGH;          // set to LOW if your relays click on at startup
const unsigned long WATCHDOG_MS = 10000;   // all off after 10 s without a command

unsigned long lastCommand = 0;
String line;

void setRelay(int ch, bool on) {
  digitalWrite(RELAY_PINS[ch], on ? RELAY_ON_LEVEL : !RELAY_ON_LEVEL);
}

void allOff() {
  for (int i = 0; i < CHANNELS; i++) setRelay(i, false);
}

void setup() {
  for (int i = 0; i < CHANNELS; i++) {
    pinMode(RELAY_PINS[i], OUTPUT);
    setRelay(i, false);
  }
  Serial.begin(115200);
  lastCommand = millis();
}

void handle(String cmd) {
  cmd.trim();
  if (cmd.length() == 0) return;
  lastCommand = millis();
  if (cmd == "HELLO") {
    Serial.printf("D2RELAY 1 %d\n", CHANNELS);
  } else if (cmd == "PING") {
    Serial.println("OK");
  } else if (cmd == "ALLOFF") {
    allOff();
    Serial.println("OK");
  } else if (cmd.startsWith("SET ")) {
    int sp = cmd.indexOf(' ', 4);
    int ch = cmd.substring(4, sp).toInt();
    int v = cmd.substring(sp + 1).toInt();
    if (ch < 1 || ch > CHANNELS || sp < 0) {
      Serial.println("ERR channel");
      return;
    }
    setRelay(ch - 1, v == 1);
    Serial.printf("OK %d %d\n", ch, v == 1 ? 1 : 0);
  } else {
    Serial.println("ERR unknown");     // e.g. an OBD program probing the port
  }
}

void loop() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n' || c == '\r') {
      handle(line);
      line = "";
    } else if (line.length() < 40) {
      line += c;
    }
  }
  if (millis() - lastCommand > WATCHDOG_MS) {
    allOff();
    lastCommand = millis();             // stay off; check again in 10 s
  }
}
