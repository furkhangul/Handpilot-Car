"""Tüm sayılar, eşikler ve adresler (README §13). Başka dosyaya sabit sayı yazılmaz."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# ---------- Kamera ----------
CAMERA_INDEX = 0
FRAME_W, FRAME_H = 640, 480          # Modeller 640x480 kareyle eğitildi, değiştirme
MIRROR = True                        # veri_topla.py ile AYNI olmalı
LOW_FPS = 15

# ---------- MediaPipe ----------
HAND_TASK = ROOT / "models" / "runtime" / "hand_landmarker.task"
DET_CONF, PRESENCE_CONF, TRACK_CONF = 0.5, 0.5, 0.5

# ---------- Modeller (models/runtime, tools/export_models.py üretir) ----------
RUNTIME_DIR = ROOT / "models" / "runtime"
CLASSES = ("gaz", "fren", "sol", "sag")   # Ortak sınıf sırası
# Ağırlık: kişi bazlı testteki güvenilirliğe göre. Hazal (MobileNetV3 v1) "sol"
# sınıfında zayıf (recall %79,9; sol -> gaz karışması var), bu yüzden yarım ağırlık.
MODEL_WEIGHTS = {"sinem": 1.0, "reyyan": 1.0, "sibel": 1.0, "hazal": 0.5}

# ---------- Karar (ensemble) ----------
# Modellerin "fren" sınıfı açık avuçtur; sürüşte açık avuç GERİ demektir (hareket seti v2, web arayüzü).
CONF_GAZ, CONF_TURN, CONF_GERI = 0.70, 0.60, 0.60   # Ağırlıklı ortalama olasılık
VOTES_GAZ, VOTES_TURN, VOTES_GERI = 2, 2, 2         # Bu sınıfı ilk sıraya koyan model sayısı
EXT_RATIO = 1.15                 # Parmak açık eşiği (README §10.3; veriyle ayarlanır)
THUMB_TURN_RATIO = 1.05          # Yön hareketinde başparmak dışarıda eşiği (açılı duruşa toleranslı)
TURN_MAX_ANGLE_DEG = 55          # Yön için başparmağın (2 -> 4) yataydan en fazla sapması

# ---------- Onay ve zaman ----------
FRAMES_GAZ, FRAMES_TURN, FRAMES_GERI = 5, 2, 2
FRAMES_PIVOT = 3
HELD_RELEASE_FRAMES = 2          # Yerinde dönüş: hareket bu kadar kare görülmezse dur
HAND_LOST_STOP_S = 0.5
UNKNOWN_STOP_S = 1.0

# ---------- Hız ----------
SPEED_MIN = 120
SPEED_MAX = 255
SPEED_NORMAL = 230
SPEED_REVERSE = 190              # Geri hızı (arayüzden motor hızı değişince orantılı ayarlanır)
TURN_STARTS_FORWARD = True       # True: duruyorken 👈/👉 = anında İLERİ SOL / İLERİ SAĞ
PIVOT_WHEN_STOPPED = False       # True: duruyorken 👈/👉 = yerinde dönüş (tutulduğu sürece)
SPEED_PIVOT = 190

# ---------- Ağ ----------
CAR_URL = "http://192.168.4.1"   # Aracın kendi ağı (HandPilot-Car)
CAR_URL_HOME = "http://handpilot.local"   # Araç ev WiFi'ındaysa (önce bu denenir)
HTTP_TIMEOUT_S = 0.5
HEARTBEAT_S = 0.3
MAX_REQ_PER_S = 10
FAIL_LIMIT = 3

# ---------- Kayıt ----------
LOG_DIR = ROOT / "logs"
