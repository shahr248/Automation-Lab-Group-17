// בדיקת חיווט: המנוע מסתובב לאט לכיוון אחד ואז לשני, והמונה של המקודד מודפס
#define ENA 9
#define IN1 7
#define IN2 8
#define ENC_A 2
#define ENC_B 3

volatile long ticks = 0;

void onA() {
  if (digitalRead(ENC_B) == digitalRead(ENC_A)) ticks++;
  else ticks--;
}

void drive(int speed) {          // -255..255
  digitalWrite(IN1, speed > 0);
  digitalWrite(IN2, speed < 0);
  analogWrite(ENA, abs(speed));
}

void setup() {
  Serial.begin(9600);
  pinMode(ENA, OUTPUT); pinMode(IN1, OUTPUT); pinMode(IN2, OUTPUT);
  pinMode(ENC_A, INPUT_PULLUP); pinMode(ENC_B, INPUT_PULLUP);
  attachInterrupt(digitalPinToInterrupt(ENC_A), onA, CHANGE);
}

void loop() {
  drive(120);  delay(1000);
  drive(0);    delay(500);
  Serial.print("forward ticks: "); Serial.println(ticks);
  drive(-120); delay(1000);
  drive(0);    delay(500);
  Serial.print("back ticks: ");    Serial.println(ticks);
  delay(1000);
}
