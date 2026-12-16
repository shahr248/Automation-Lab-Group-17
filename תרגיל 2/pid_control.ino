// תרגיל 2 - בקרת PID של מטוטלת הפוכה
//
// אופן העבודה:
// 1. מעמידים את המטוטלת אנכית כלפי מעלה ומדליקים את הארדואינו (או שולחים z) - זה האפס.
// 2. מסיטים את המטוטלת ביד לזווית התחלה של עד 45 מעלות לכל כיוון (אפשר לבדוק את הזווית עם a).
// 3. שולחים בשורה אחת: Kp Ki Kd target   (למשל: 22 0 0 3)
//    זווית היעד מוחלטת (ביחס לאפס) ומוגבלת לטווח של 15 מעלות לכל כיוון.
// 4. הבקר רץ 5 שניות ומדפיס: זמן[ms], זווית[deg], פקודה[PWM], ובסוף שורת סיכום.
//
// פקודות נוספות:
//   z - איפוס: המיקום הנוכחי (מטוטלת אנכית למעלה) הוא אפס
//   a - הדפסת הזווית הנוכחית

#define ENA 9
#define IN1 7
#define IN2 8
#define ENC_A 2
#define ENC_B 3

#define TICKS_PER_REV 440.0          // נמדד: 220 צעדים לסיבוב בספירה כפולה -> 440 בספירה מלאה
#define TICKS_PER_DEG (TICKS_PER_REV / 360.0)
#define DT_MS 10                     // זמן דגימה
#define RUN_MS 5000                  // משך כל ניסוי
#define U_MAX 255                    // רוויה של הפקודה
#define TARGET_MAX 15.0              // זווית יעד מותרת: עד 15 מעלות לכל כיוון
#define START_MAX 45.0               // זווית התחלה מותרת: עד 45 מעלות לכל כיוון

volatile long ticks = 0;

// ספירה מלאה: כל שינוי בשני הערוצים
void onA() { if (digitalRead(ENC_B) == digitalRead(ENC_A)) ticks++; else ticks--; }
void onB() { if (digitalRead(ENC_A) != digitalRead(ENC_B)) ticks++; else ticks--; }

float readAngle() {
  noInterrupts(); long t = ticks; interrupts();
  return -t / TICKS_PER_DEG;         // מינוס: כדי שפקודה חיובית תיתן זווית חיובית
}

void zeroAngle() {                   // האפס נקבע רק כאן - לא בתחילת כל ריצה
  noInterrupts(); ticks = 0; interrupts();
  Serial.println("zeroed: angle = 0 (pendulum upright)");
}

void drive(int u) {                  // -255..255
  digitalWrite(IN1, u > 0);
  digitalWrite(IN2, u < 0);
  analogWrite(ENA, abs(u));
}

void setup() {
  Serial.begin(115200);
  Serial.setTimeout(200);            // המתנה לסוף שורה (גם בלי תו סוף שורה)
  pinMode(ENA, OUTPUT); pinMode(IN1, OUTPUT); pinMode(IN2, OUTPUT);
  drive(0);
  pinMode(ENC_A, INPUT_PULLUP); pinMode(ENC_B, INPUT_PULLUP);
  attachInterrupt(digitalPinToInterrupt(ENC_A), onA, CHANGE);
  attachInterrupt(digitalPinToInterrupt(ENC_B), onB, CHANGE);
  Serial.println("Upright position at power-up = 0 deg. Commands: z = zero, a = angle");
  Serial.println("Move pendulum by hand (up to 45 deg), then send: Kp Ki Kd target_deg (target up to 15 deg)");
}

void runPID(float kp, float ki, float kd, float target) {
  float start = readAngle();         // זווית ההתחלה, אחרי ההסטה ביד
  float step = target - start;       // גודל הקפיצה שהבקר צריך לבצע
  float sgn = (step >= 0) ? 1 : -1;  // כיוון התנועה הנדרש
  float absStep = sgn * step;

  float integral = 0, prevErr = step;
  float dt = DT_MS / 1000.0;
  Serial.print("Kp="); Serial.print(kp); Serial.print(" Ki="); Serial.print(ki);
  Serial.print(" Kd="); Serial.print(kd); Serial.print(" target="); Serial.print(target);
  Serial.print(" start="); Serial.println(start, 2);
  Serial.println("t_ms,angle_deg,u");

  float peak = 0, angle = start;     // peak = ההתקדמות המקסימלית בכיוון היעד
  long t10 = -1, t90 = -1;

  unsigned long t0 = millis(), next = t0;
  while (millis() - t0 < RUN_MS) {
    while (millis() < next) {}
    next += DT_MS;

    angle = readAngle();
    float err = target - angle;
    long tn = millis() - t0;
    float progress = sgn * (angle - start);   // כמה התקדמנו מההתחלה לכיוון היעד
    if (progress > peak) peak = progress;
    if (t10 < 0 && progress >= 0.1 * absStep) t10 = tn;
    if (t90 < 0 && progress >= 0.9 * absStep) t90 = tn;
    integral += err * dt;
    float deriv = (err - prevErr) / dt;
    prevErr = err;

    float u = kp * err + ki * integral + kd * deriv;
    if (u > U_MAX)  { u = U_MAX;  integral -= err * dt; }   // מניעת הצטברות ברוויה
    if (u < -U_MAX) { u = -U_MAX; integral -= err * dt; }
    drive((int)u);

    Serial.print(tn);       Serial.print(',');
    Serial.print(angle, 2); Serial.print(',');
    Serial.println((int)u);
  }
  drive(0);

  // סיכום הריצה: החריגה וזמן העלייה מחושבים ביחס לקפיצה מזווית ההתחלה ליעד
  float overshoot = (absStep > 0 && peak > absStep) ? (peak - absStep) / absStep * 100.0 : 0;
  Serial.println("---- summary ----");
  Serial.print("start_deg=");     Serial.print(start, 2);
  Serial.print("  peak_deg=");    Serial.print(start + sgn * peak, 2);
  Serial.print("  overshoot_%="); Serial.print(overshoot, 1);
  Serial.print("  rise_ms=");
  if (t10 >= 0 && t90 >= 0) Serial.print(t90 - t10); else Serial.print("none");
  Serial.print("  final_deg=");   Serial.print(angle, 2);
  Serial.print("  ess_deg=");     Serial.println(target - angle, 2);
  Serial.println("done");
}

void loop() {
  if (!Serial.available()) return;

  // קוראים שורה שלמה, כך שתו סוף שורה שמגיע באיחור לא יפעיל ריצה ריקה
  String line = Serial.readStringUntil('\n');
  line.replace(',', ' ');            // מאפשר גם הפרדה בפסיקים
  line.trim();
  if (line.length() == 0) return;

  char c = line[0];
  if (c == 'z' || c == 'Z') {        // איפוס
    zeroAngle();
    return;
  }
  if (c == 'a' || c == 'A') {        // הדפסת הזווית הנוכחית
    Serial.print("angle_deg="); Serial.println(readAngle(), 2);
    return;
  }

  // פענוח ארבעה מספרים: Kp Ki Kd target
  float v[4];
  int n = 0;
  const char* p = line.c_str();
  char* end;
  while (n < 4) {
    double x = strtod(p, &end);
    if (end == p) break;             // אין עוד מספר
    v[n++] = x;
    p = end;
  }
  if (n < 4) {
    Serial.println("error: send 4 numbers: Kp Ki Kd target  (or z / a)");
    return;
  }
  float kp = v[0], ki = v[1], kd = v[2], target = v[3];

  if (abs(target) > TARGET_MAX) {    // דרישת התרגיל: זווית יעד עד 15 מעלות
    Serial.println("error: target must be between -15 and 15 deg");
    return;
  }
  float start = readAngle();
  if (abs(start) > START_MAX) {      // דרישת התרגיל: התחלה עד 45 מעלות
    Serial.print("warning: start angle "); Serial.print(start, 2);
    Serial.println(" deg is beyond 45 deg");
  }
  runPID(kp, ki, kd, target);
}
