// HandPilot-Car firmware ayarları (README §12, §13) — TB6612FNG + Ön Direksiyon Servosu.
#pragma once

// ---------- WiFi erişim noktası ----------
#define AP_SSID      "HandPilot-Car"
#define AP_PASSWORD  "handpilot2026"   // En az 8 karakter. Sunumdan önce değiştirin.
// Ev ağı adı/şifresi wifi_secrets.h içinde (git'e girmez). Bulunamazsa yukarıdaki ağ açılır.
#define MDNS_NAME        "handpilot"     // Ev ağında http://handpilot.local
#define HOME_TIMEOUT_MS  10000
#define HOME_TRIES       1               // Ağ bulunamazsa tarama tekrarı (hotspot geç görünebilir)

// ---------- TB6612FNG pinleri (fiziksel bağlantıya göre doğrulandı) ----------
#define PIN_PWMA  18   // Sol arka DC motor hız kontrol PWM
#define PIN_AIN1  19   // Sol arka DC motor yön 1
#define PIN_AIN2  21   // Sol arka DC motor yön 2
#define PIN_PWMB  22   // Sağ arka DC motor hız kontrol PWM
#define PIN_BIN1  23   // Sağ arka DC yön 1
#define PIN_BIN2  25   // Sağ arka DC yön 2
#define PIN_STBY  26   // Sürücü etkinleştirme (LOW = kapalı, HIGH = aktif)
#define PIN_VBAT  34   // 10k/10k bölücü (takılı değilse /status vbat anlamsız olur)

// ---------- Ön direksiyon servosu ----------
#define PIN_SERVO          13    // Servo sarı sinyal kablosu (50 Hz PWM)
#define SERVO_PWM_FREQ     50    // 50 Hz standart servo
#define SERVO_PWM_BITS     14    // 14-bit çözünürlük (0..16383)
#define SERVO_CENTER       90    // Varsayılan düz gidiş açısı (arayüzden kalıcı ayarlanabilir)
#define SERVO_TURN_OFFSET  32    // Ortadan sola/sağa dönüş açısı (±32°)
#define SERVO_MIN_ANGLE    40    // Mekanik güvenli alt sınır
#define SERVO_MAX_ANGLE    140   // Mekanik güvenli üst sınır
#define INVERT_SERVO       1     // Fiziksel servo yönü: 1 = L(+), R(-); ters ise 0 yapın

// Motor ters dönüyorsa kablo değiştirmek yerine bunu 1 yapın
#define INVERT_LEFT   0
#define INVERT_RIGHT  0

// ---------- Sürüş ----------
#define PWM_FREQ     1000   // 1 kHz DC motor PWM (düşük hızda güçlü kalkış torku)
#define PWM_BITS     8
#define MIN_PWM      120    // Ölü bölge: masada ölçün, motor dönmeye başladığı değer
#define TURN_INNER   0.72f  // Kavis alırken iç teker oranı (hızlı ve akıcı dönüş)
#define PIVOT_SCALE  1.0f   // Yerinde dönüşte teker hızı = s × bu
#define WATCHDOG_MS  1000   // Bu kadar komut gelmezse dur
#define VBAT_DIVIDER 2.0f
