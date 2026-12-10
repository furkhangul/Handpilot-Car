"""HandPilot-Car web köprüsü: web arayüzü + canlı sürüş (kamera -> model -> ESP32).

Sunucu açılınca kamera ve model hemen çalışır; araç bağlı olsun olmasın tahmin arayüzde görünür.
Araç arka planda aranır, bulununca bağlanır. Araca komut yalnızca "Sürüşü başlat" denince gider.

Kullanım:
    python web_server.py                          # http://localhost:4173
    python web_server.py --url http://192.168.4.1 # araç adresi elle

Uç noktalar:
    GET  /api/state         anlık durum (JSON)
    GET  /api/stream        el iskeleti çizili kamera görüntüsü (MJPEG)
    POST /api/drive         {"on": true|false}  araca komut göndermeyi aç / kapat
    POST /api/stop          acil dur: araca /stop, sürüş kapanır (kamera açık kalır)
    GET  /api/car/status    ESP32 /status (pil, son komut yaşı)
"""

from __future__ import annotations

import argparse
import ipaddress
import json
import os
import socket
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

import cv2
import numpy as np
import requests

from handpilot import config
from handpilot.car_client import CarClient, SerialCarClient, find_car_url, find_serial_port
from handpilot.controller import Controller, DriveCommand

WEB_DIR = config.ROOT / "web-arayuzu"
DEFAULT_MODELS = ("sinem", "reyyan", "sibel")
LABELS_TR = {"fren": "geri"}                    # Modellerdeki "fren" sınıfı sürüşte GERİ'dir
# El iskeleti renkleri (BGR): avuç mor, her parmak ayrı renk (sitenin paleti)
PALM = (255, 92, 123)                                   # mor   #7b5cff
FINGER_COLORS = [(61, 106, 255),                        # başparmak   turuncu  #ff6a3d
                 (67, 255, 217),                        # işaret      asit     #d9ff43
                 (255, 216, 116),                       # orta        gök      #74d8ff
                 (168, 92, 255),                        # yüzük       pembe    #ff5ca8
                 (255, 140, 200)]                       # serçe       lila     #c88cff
PALM_EDGES = {(0, 1), (0, 5), (5, 9), (9, 13), (13, 17), (0, 17)}


def _color(i: int):
    """Nokta i'nin rengi: 0 bilek (mor), 1-4 başparmak, 5-8 işaret ..."""
    return PALM if i == 0 else FINGER_COLORS[(i - 1) // 4]
GAMMA = 2.0        # > 1: orta tonlar koyulaşır, siyahlar derin kalır (iskelet öne çıksın)
PEAK = 150         # En açık ton: görüntü arka planda kalsın, renkli parmaklar öne çıksın


def _is_car(url: str, timeout: float = 1.0) -> bool:
    try:
        r = requests.get(f"{url}/", timeout=timeout)
        return r.ok and "HandPilot" in r.text
    except requests.RequestException:
        return False


def discover_car() -> str | None:
    """Önce handpilot.local ve 192.168.4.1; olmazsa laptopun bulunduğu ağı tarar
    (telefon hotspot'unda mDNS her zaman çalışmaz)."""
    url = find_car_url()
    if _is_car(url):
        return url
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))          # Paket gitmez; yalnızca yerel IP'yi öğrenir
            me = s.getsockname()[0]
    except OSError:
        return None
    hosts = [str(h) for h in ipaddress.ip_network(f"{me}/24", strict=False).hosts() if str(h) != me]
    with ThreadPoolExecutor(64) as ex:
        for url, ok in zip((f"http://{h}" for h in hosts), ex.map(lambda h: _is_car(f"http://{h}", 0.6), hosts)):
            if ok:
                return url
    return None


_TONE = (((np.arange(256) / 255.0) ** GAMMA) * PEAK).astype(np.uint8)   # Ton eğrisi (tablo)


def render_frame(img, hand, connections):
    """Ekranda gösterilen kare: koyu siyah-beyaz görüntü + sarı el iskeleti, yazı yok.
    (Model renkli kareyle çalışır; bu yalnızca görüntü.)"""
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    out = cv2.cvtColor(cv2.LUT(gray, _TONE), cv2.COLOR_GRAY2BGR)
    if hand.lm is not None:
        h, w = out.shape[:2]
        pts = [(int(x * w), int(y * h)) for x, y, _ in hand.lm]
        for e in connections:
            a, b = sorted((e.start, e.end))
            col = PALM if (a, b) in PALM_EDGES else _color(b)
            cv2.line(out, pts[e.start], pts[e.end], col, 3, cv2.LINE_AA)
        for i, p in enumerate(pts):
            cv2.circle(out, p, 5, _color(i), -1, cv2.LINE_AA)
            cv2.circle(out, p, 5, (255, 255, 255), 1, cv2.LINE_AA)
    return out


def builtin_camera_index() -> int | None:
    """macOS: iPhone (Continuity Camera) yakındayken 0 numaralı kamera telefon olabilir.
    Bilgisayarın yerleşik kamerasının OpenCV sırasını bulur; bulunamazsa None."""
    try:
        import AVFoundation as AV
    except ImportError:
        return None
    devs = list(AV.AVCaptureDevice.devicesWithMediaType_(AV.AVMediaTypeVideo)) + \
        list(AV.AVCaptureDevice.devicesWithMediaType_(AV.AVMediaTypeMuxed))
    for i, d in enumerate(devs):
        if str(d.deviceType()) == "AVCaptureDeviceTypeBuiltInWideAngleCamera":
            return i
    return None


class Pilot:
    """Kamera + model döngüsü sunucu açıkken hep çalışır. Araç ayrı bir thread'de aranır."""

    def __init__(self, models: list[str], camera: int | None, url: str | None) -> None:
        self.model_names = models
        self.camera = camera
        self.fixed_url = url
        self._lock = threading.Lock()
        self._frame_cv = threading.Condition()
        self._jpeg: bytes | None = None
        self._frame_id = 0
        self._quit = threading.Event()
        self._t0 = time.monotonic()
        self.car: CarClient | None = None
        self.armed = False             # Araca sürüş komutu gönderilsin mi
        self.speed = config.SPEED_NORMAL
        self.servo_center = 90
        self.state: dict = {
            "phase": "başlatılıyor", "camera_ok": False, "armed": False,
            "car_url": None, "car_link": None, "car_search": True, "link_ok": False, "ping_ms": None,
            "speed": self.speed, "servo_center": self.servo_center,
            "fps": 0.0, "hand": 0, "label": "yok", "confidence": 0.0, "probs": {},
            "cmd": {"d": 0, "speed": 0, "turn": "N", "mode": "DURUYOR", "reason": "init"},
        }

    # ---------- durum ----------
    def snapshot(self) -> dict:
        with self._lock:
            return dict(self.state)

    def _set(self, **kw) -> None:
        with self._lock:
            self.state.update(kw)

    # ---------- kontrol ----------
    def start(self) -> None:
        threading.Thread(target=self._loop_forever, name="pilot", daemon=True).start()
        threading.Thread(target=self._car_watch, name="car_watch", daemon=True).start()
        threading.Thread(target=self._frame_watchdog, name="watchdog", daemon=True).start()

    def _frame_watchdog(self, limit: float = 30.0) -> None:
        """Kamera çağrısı donarsa (macOS'ta kamera açılırken takılabiliyor) thread içinden kurtarılamaz:
        araç durdurulur ve süreç kapanır; tools/web_baslat.sh onu birkaç saniyede yeniden başlatır."""
        last_id, last_t = -1, time.monotonic()
        while not self._quit.wait(2):
            with self._frame_cv:
                fid = self._frame_id
            if fid != last_id:
                last_id, last_t = fid, time.monotonic()
            elif time.monotonic() - last_t > limit:
                print(f"Kare gelmiyor ({limit:.0f} sn): sunucu yeniden başlatılıyor", flush=True)
                try:
                    self.emergency_stop()
                finally:
                    os._exit(3)

    def _loop_forever(self) -> None:
        """Kamera/model döngüsü beklenmeyen bir hatayla ölürse güvenle durdurup yeniden başlatır."""
        while not self._quit.is_set():
            try:
                self._loop()
                return
            except Exception as e:   # noqa: BLE001
                print(f"pilot hatası (yeniden başlatılıyor): {e!r}", flush=True)
                self.set_armed(False)
                car = self.car
                if car:
                    car.stop_now()
                self._set(phase="yeniden başlıyor", camera_ok=False)
                self._quit.wait(2)

    def set_armed(self, on: bool) -> None:
        self.armed = on
        self._set(armed=on)

    def set_speed(self, speed: int) -> int:
        val = max(config.SPEED_MIN, min(config.SPEED_MAX, int(speed)))
        self.speed = val
        self._set(speed=val)
        return val

    def set_servo_center(self, center: int) -> int:
        val = max(60, min(120, int(center)))
        self.servo_center = val
        self._set(servo_center=val)
        car = self.car
        if car:
            car.set_servo_center(val)
        return val

    def center_steering(self) -> None:
        car = self.car
        if car:
            car.center_steering()

    def emergency_stop(self) -> None:
        self.set_armed(False)
        car = self.car
        if car:
            car.set_latest(DriveCommand(0, 0, "N", "estop"))
            car.stop_now()   # Olmazsa ESP32 watchdog'u 1 sn içinde yine durdurur

    def shutdown(self) -> None:
        self.emergency_stop()
        self._quit.set()
        if self.car:
            self.car.close()

    # ---------- araç ----------
    def _car_watch(self) -> None:
        """Beklenmeyen bir hata arama döngüsünü öldürmesin: kısa bekleyip yeniden dener."""
        while not self._quit.is_set():
            try:
                self._car_watch_inner()
            except Exception as e:   # noqa: BLE001
                print(f"car_watch hatası (yeniden denenecek): {e!r}", flush=True)
                car, self.car = self.car, None
                if car:
                    try:
                        car.close()
                    except Exception:   # noqa: BLE001
                        pass
                self._set(car_url=None, car_link=None, link_ok=False)
                self._quit.wait(2)

    def _car_watch_inner(self) -> None:
        """Araç yoksa arar: önce USB kablosu, sonra WiFi. Bağlantı 5 sn koparsa (kablo çekildi,
        araç yeniden başlayıp IP değiştirdi) yeniden arar; kablo çekilince WiFi'a geçer."""
        lost_since = None
        while not self._quit.is_set():
            car = self.car
            if car is None:
                self._set(car_search=True, link_ok=False, ping_ms=None)
                new: CarClient | None = None
                port = None if self.fixed_url else find_serial_port()
                if port:
                    new = SerialCarClient(port).open()   # Kart açılışı ~25 sn sürebilir
                if new is None:
                    url = self.fixed_url if self.fixed_url and _is_car(self.fixed_url) else (
                        None if self.fixed_url else discover_car())
                    new = CarClient(url) if url else None
                if new:
                    self.set_armed(False)   # Simülasyonda sürerken araç bağlanırsa birden kalkmasın
                    st = new.status()
                    if st and "servo_center" in st:
                        sc = max(60, min(120, int(st["servo_center"])))
                        self.servo_center = sc
                        self._set(servo_center=sc)
                    new.center_steering()
                    self.car = new.start()
                    self._set(car_url=new.url, car_search=False, car_link="usb" if new.url.startswith("usb:") else "wifi")
                    lost_since = None
                else:
                    self._quit.wait(3)
                continue
            lost_since = None if car.link_ok else (lost_since or time.monotonic())
            if lost_since and time.monotonic() - lost_since > 5:
                self.car = None
                car.close()
                self._set(car_url=None, car_link=None)
            self._quit.wait(1)

    # ---------- kamera + model ----------
    def _open_camera(self):
        idx = self.camera if self.camera is not None else (builtin_camera_index() or 0)
        cap = cv2.VideoCapture(idx)
        if not cap.isOpened():
            cap.release()
            return None
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, config.FRAME_W)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, config.FRAME_H)
        return cap

    def _loop(self) -> None:
        from handpilot.gesture import GestureEnsemble
        from handpilot.landmarks import HandTracker
        from main import open_log

        self._set(phase="model yükleniyor")
        ensemble = GestureEnsemble(self.model_names)
        tracker = HandTracker()
        logf, log = open_log()
        ctrl = Controller()
        cap = self._open_camera()
        last, fps, frame_no, misses = time.monotonic(), 0.0, 0, 0
        try:
            while not self._quit.is_set():
                ok, img = cap.read() if cap is not None else (False, None)
                if not ok:
                    # Kare yok: araç HEMEN durur (yoksa son komut heartbeat ile gitmeye devam ederdi)
                    car = self.car
                    if car and ctrl.driving:
                        car.set_latest(ctrl.exit())
                    misses += 1
                    if misses > 40 or cap is None:
                        self._set(phase="kamera bekleniyor", camera_ok=False)
                        if cap is not None:
                            cap.release()
                        self._quit.wait(1.5)
                        cap = self._open_camera()
                        misses = 0
                    else:
                        time.sleep(0.05)
                    continue
                if misses or not self.state["camera_ok"]:
                    self._set(phase="çalışıyor", camera_ok=True)
                misses = 0
                if config.MIRROR:
                    img = cv2.flip(img, 1)
                now = time.monotonic()
                t0 = time.perf_counter()
                hand = tracker.process(img, now - self._t0)
                res = ensemble.classify(hand, now)
                infer_ms = (time.perf_counter() - t0) * 1000

                car = self.car
                link_ok = bool(car and car.link_ok)
                ctrl.set_speed(self.speed)
                # Araç yokken sürüş ekranda simüle edilir; araç varken bağlantı koparsa durur
                cmd = ctrl.update(res, (link_ok if car else True) and self.armed)
                if car:
                    car.set_latest(cmd)

                frame_no += 1
                dt = max(now - last, 1e-6)
                fps = 0.9 * fps + 0.1 / dt if fps else 1 / dt
                last = now
                ping = car.ping_ms if car else None
                log.writerow([int((now - self._t0) * 1000), frame_no, f"{fps:.1f}", hand.count, res.label,
                              f"{res.confidence:.3f}", int(res.rule_ok),
                              "|".join(f"{k}={v}" for k, v in res.votes.items()),
                              cmd.d, cmd.speed, cmd.turn, cmd.reason, int(link_ok),
                              "" if ping is None else f"{ping:.0f}", f"{infer_ms:.1f}"])

                view = render_frame(img, hand, tracker.connections)
                ok, buf = cv2.imencode(".jpg", view, [cv2.IMWRITE_JPEG_QUALITY, 75])
                if ok:
                    with self._frame_cv:
                        self._jpeg, self._frame_id = buf.tobytes(), self._frame_id + 1
                        self._frame_cv.notify_all()
                self._set(
                    link_ok=link_ok, ping_ms=None if ping is None or not link_ok else round(ping),
                    fps=round(fps, 1), hand=hand.count, label=res.label, confidence=round(res.confidence, 3),
                    probs={LABELS_TR.get(c, c): round(p, 3) for c, p in zip(config.CLASSES, res.probs)},
                    cmd={"d": cmd.d, "speed": cmd.speed, "turn": cmd.turn, "mode": cmd.mode,
                         "reason": cmd.reason})
        finally:
            if self.car:
                self.car.set_latest(ctrl.exit())
            if cap is not None:
                cap.release()
            tracker.close()
            logf.close()

    def frames(self):
        """MJPEG için: yeni kare geldikçe verir."""
        seen = -1
        while not self._quit.is_set():
            with self._frame_cv:
                if not self._frame_cv.wait_for(lambda: self._frame_id != seen, timeout=2):
                    continue
                seen, jpeg = self._frame_id, self._jpeg
            if jpeg:
                yield jpeg


def make_handler(pilot: Pilot):
    class Handler(SimpleHTTPRequestHandler):
        def __init__(self, *a, **kw):
            super().__init__(*a, directory=str(WEB_DIR), **kw)

        def end_headers(self):
            # Tarayıcı eski sayfayı / betiği önbellekten göstermesin: her açılışta en güncel sürüm gelsin
            if not self.path.startswith("/api/"):
                self.send_header("Cache-Control", "no-store, max-age=0")
            super().end_headers()

        def send_head(self):
            # If-Modified-Since'e 304 dönülmesin (önbellekteki eski dosya kullanılmasın)
            del self.headers["If-Modified-Since"]
            return super().send_head()

        def log_message(self, fmt, *args):  # /api/state sık gelir, terminali doldurmasın
            if not self.path.startswith("/api/"):
                super().log_message(fmt, *args)

        def _json(self, obj, status=HTTPStatus.OK):
            body = json.dumps(obj, ensure_ascii=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            path = self.path.split("?")[0]
            if path == "/api/state":
                return self._json(pilot.snapshot())
            if path == "/api/car/status":
                car = pilot.car
                st = car.status() if car else None
                return self._json({"ok": True, **st} if st else {"ok": False})
            if path == "/api/stream":
                return self._stream()
            return super().do_GET()

        def do_POST(self):
            path = self.path.split("?")[0]
            n = int(self.headers.get("Content-Length") or 0)
            try:
                body = json.loads(self.rfile.read(n) or b"{}")
            except ValueError:
                body = {}
            if path == "/api/drive":
                pilot.set_armed(bool(body.get("on")))
                return self._json({"ok": True})
            if path == "/api/speed":
                try:
                    val = pilot.set_speed(int(body.get("speed", config.SPEED_NORMAL)))
                except (TypeError, ValueError):
                    return self._json({"ok": False}, HTTPStatus.BAD_REQUEST)
                return self._json({"ok": True, "speed": val})
            if path == "/api/servo":
                try:
                    val = pilot.set_servo_center(int(body.get("center", 90)))
                except (TypeError, ValueError):
                    return self._json({"ok": False}, HTTPStatus.BAD_REQUEST)
                return self._json({"ok": True, "servo_center": val})
            if path == "/api/center":
                pilot.center_steering()
                return self._json({"ok": True, "servo_center": pilot.servo_center})
            if path == "/api/stop":
                pilot.emergency_stop()
                return self._json({"ok": True})
            self.send_error(HTTPStatus.NOT_FOUND)

        def _stream(self):
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            try:
                for jpeg in pilot.frames():
                    self.wfile.write(b"--frame\r\nContent-Type: image/jpeg\r\n")
                    self.wfile.write(f"Content-Length: {len(jpeg)}\r\n\r\n".encode())
                    self.wfile.write(jpeg + b"\r\n")
            except (BrokenPipeError, ConnectionResetError):
                pass

    return Handler


def main() -> None:
    ap = argparse.ArgumentParser(description="HandPilot-Car web köprüsü")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=4173)
    ap.add_argument("--camera", type=int, default=None,
                    help="Kamera sırası. Verilmezse bilgisayarın yerleşik kamerası (iPhone değil) seçilir")
    ap.add_argument("--models", default=",".join(DEFAULT_MODELS), help=argparse.SUPPRESS)
    ap.add_argument("--url", default=None, help="araç adresi; boşsa otomatik bulunur")
    args = ap.parse_args()

    models = [n.strip() for n in args.models.split(",") if n.strip()]
    missing = [n for n in models if not (config.RUNTIME_DIR / f"{n}.tflite").exists()]
    if missing:
        raise SystemExit("Model dosyası eksik (models/runtime).")
    pilot = Pilot(models, args.camera, args.url)
    pilot.start()
    server = ThreadingHTTPServer((args.host, args.port), make_handler(pilot))
    server.daemon_threads = True
    print(f"HandPilot-Car web: http://localhost:{args.port}")
    print("Durdurmak için Ctrl+C (araç da durur).")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        pilot.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
