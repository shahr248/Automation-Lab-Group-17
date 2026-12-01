// תרגיל 2 - בקרת PID על זווית המנוע
// שולחים בשורה אחת: Kp Ki Kd target   (למשל: 5 0 0.2 3)
// הקוד מאפס את הזווית, מריץ בקרה 3 שניות ומדפיס: זמן[ms], זווית[deg], פקודה[PWM]

#define ENA 9
#define IN1 7
#define IN2 8
#define ENC_A 2
#define ENC_B 3

#define TICKS_PER_REV 440.0          // נמדד: 220 צעדים לסיבוב בספירה כפולה -> 440 בספירה מלאה
#define TICKS_PER_DEG (TICKS_PER_REV / 360.0)
#define DT_MS 10                     // זמן דגימה
#define RUN_MS 3000                  // משך כל ניסוי
#define U_MAX 255                    // רוויה של הפקודה

volatile long ticks = 0;

// ספירה מלאה: כל שינוי בשני הערוצים
void onA() { if (digitalRead(ENC_B) == digitalRead(ENC_A)) ticks++; else ticks--; }
void onB() { if (digitalRead(ENC_A) != digitalRead(ENC_B)) ticks++; else ticks--; }

float readAngle() {
  noInterrupts(); long t = ticks; interrupts();
  return -t / TICKS_PER_DEG;         // מינוס: כדי שפקודה חיובית תיתן זווית חיובית
}

void drive(int u) {                  // -255..255
  digitalWrite(IN1, u > 0);
  digitalWrite(IN2, u < 0);
  analogWrite(ENA, abs(u));
}

void setup() {
  Serial.begin(115200);
  pinMode(ENA, OUTPUT); pinMode(IN1, OUTPUT); pinMode(IN2, OUTPUT);
  drive(0);
  pinMode(ENC_A, INPUT_PULLUP); pinMode(ENC_B, INPUT_PULLUP);
  attachInterrupt(digitalPinToInterrupt(ENC_A), onA, CHANGE);
  attachInterrupt(digitalPinToInterrupt(ENC_B), onB, CHANGE);
  Serial.println("Send: Kp Ki Kd target_deg");
}

void runPID(float kp, float ki, float kd, float target) {
  noInterrupts(); ticks = 0; interrupts();
  float integral = 0, prevErr = target;
  float dt = DT_MS / 1000.0;
  Serial.print("Kp="); Serial.print(kp); Serial.print(" Ki="); Serial.print(ki);
  Serial.print(" Kd="); Serial.print(kd); Serial.print(" target="); Serial.println(target);
  Serial.println("t_ms,angle_deg,u");

  float sgn = (target >= 0) ? 1 : -1;  // כדי שהמדדים יעבדו גם במטרה שלילית
  float peak = 0, angle = 0;
  long t10 = -1, t90 = -1;

  unsigned long t0 = millis(), next = t0;
  while (millis() - t0 < RUN_MS) {
    while (millis() < next) {}
    next += DT_MS;

    angle = readAngle();
    float err = target - angle;
    long tn = millis() - t0;
    if (sgn * angle > peak) peak = sgn * angle;
    if (t10 < 0 && sgn * angle >= 0.1 * sgn * target) t10 = tn;
    if (t90 < 0 && sgn * angle >= 0.9 * sgn * target) t90 = tn;
    integral += err * dt;
    float deriv = (err - prevErr) / dt;
    prevErr = err;

    float u = kp * err + ki * integral + kd * deriv;
    if (u > U_MAX)  { u = U_MAX;  integral -= err * dt; }   // מניעת הצטברות ברוויה
    if (u < -U_MAX) { u = -U_MAX; integral -= err * dt; }
    drive((int)u);

    Serial.print(millis() - t0); Serial.print(',');
    Serial.print(angle, 2);      Serial.print(',');
    Serial.println((int)u);
  }
  drive(0);

  // סיכום הריצה: בדיוק המדדים שנדרשים לדוח
  float absT = sgn * target;
  float overshoot = (peak > absT && absT > 0) ? (peak - absT) / absT * 100.0 : 0;
  Serial.println("---- summary ----");
  Serial.print("peak_deg=");      Serial.print(sgn * peak, 2);
  Serial.print("  overshoot_%="); Serial.print(overshoot, 1);
  Serial.print("  rise_ms=");
  if (t10 >= 0 && t90 >= 0) Serial.print(t90 - t10); else Serial.print("none");
  Serial.print("  final_deg=");   Serial.print(angle, 2);
  Serial.print("  ess_deg=");     Serial.println(target - angle, 2);
  Serial.println("done");
}

void loop() {
  if (Serial.available()) {
    float kp = Serial.parseFloat();
    float ki = Serial.parseFloat();
    float kd = Serial.parseFloat();
    float target = Serial.parseFloat();
    while (Serial.available()) Serial.read();
    runPID(kp, ki, kd, target);
  }
}
