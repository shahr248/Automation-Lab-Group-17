// ספירת צעדים לסיבוב: המנוע כבוי, מסובבים ביד ורואים את המונה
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

void setup() {
  Serial.begin(9600);
  pinMode(ENA, OUTPUT); pinMode(IN1, OUTPUT); pinMode(IN2, OUTPUT);
  digitalWrite(ENA, LOW); digitalWrite(IN1, LOW); digitalWrite(IN2, LOW);  // המנוע כבוי
  pinMode(ENC_A, INPUT_PULLUP); pinMode(ENC_B, INPUT_PULLUP);
  attachInterrupt(digitalPinToInterrupt(ENC_A), onA, CHANGE);
}

void loop() {
  Serial.print("ticks: "); Serial.println(ticks);
  delay(300);
}
