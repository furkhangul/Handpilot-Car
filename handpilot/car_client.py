"""DriveCommand -> araç: WiFi üstünden HTTP (README §11) ya da USB kablosundan seri (SerialCarClient). Arka plan thread'i: ana döngü ağ yüzünden hiç beklemez.

Komut değişince HEMEN, değişmezse HEARTBEAT_S'de bir gönderilir. DUR oran sınırına takılmaz.
FAIL_LIMIT ardışık hata -> link_ok = False (controller aracı durdurur, kalkışa izin vermez).
"""

from __future__ import annotations

import socket
import threading
import time
from urllib.parse import urlsplit

import requests

from handpilot import config
from handpilot.controller import DriveCommand


def find_car_url() -> str:
    """Önce ev ağı (handpilot.local), olmazsa aracın kendi ağı. .local adı bir kez IP'ye çevrilir:
    her istekte mDNS sorgusu gecikme eklemesin."""
    for url in (config.CAR_URL_HOME, config.CAR_URL):
        try:
            ip = socket.gethostbyname(urlsplit(url).hostname)
            r = requests.get(f"http://{ip}/", timeout=1.0)
            if r.ok and "HandPilot" in r.text:
                return f"http://{ip}"
        except (OSError, requests.RequestException):
            continue
    return config.CAR_URL


class CarClient:
    def __init__(self, url: str = config.CAR_URL) -> None:
        self.url = url.rstrip("/")
        self._s = requests.Session()
        self._latest: DriveCommand | None = None
        self._sent: DriveCommand | None = None
        self._seq = 0
        self._fails = 0
        self._wake = threading.Event()
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._times: list[float] = []
        self.ping_ms: float | None = None
        self._thread = threading.Thread(target=self._run, name="car_client", daemon=True)

    @property
    def link_ok(self) -> bool:
        return self._fails < config.FAIL_LIMIT

    def start(self) -> CarClient:
        self._thread.start()
        return self

    def set_latest(self, cmd: DriveCommand) -> None:
        """Bloklamaz. En son komut kazanır."""
        with self._lock:
            self._latest = cmd
        if cmd != self._sent:
            self._wake.set()

    # ---------- taşıma (alt sınıf değiştirir) ----------
    def _transport(self, params: dict) -> bool:
        try:
            r = self._s.get(f"{self.url}/cmd", params=params, timeout=config.HTTP_TIMEOUT_S)
            return r.status_code == 200
        except requests.RequestException:
            return False

    def stop_now(self) -> bool:
        """Kuyruğu beklemeden anında DUR."""
        try:
            return self._s.get(f"{self.url}/stop", timeout=config.HTTP_TIMEOUT_S).ok
        except Exception:
            return False

    def status(self) -> dict | None:
        try:
            return self._s.get(f"{self.url}/status", timeout=1.0).json()
        except (requests.RequestException, ValueError):
            return None

    def set_servo_center(self, center: int) -> bool:
        try:
            return self._s.get(f"{self.url}/servo", params={"center": int(center)}, timeout=0.6).ok
        except Exception:
            return False

    def center_steering(self) -> bool:
        try:
            return self._s.get(f"{self.url}/center", timeout=0.6).ok
        except Exception:
            return False

    def _send(self, cmd: DriveCommand) -> bool:
        self._seq += 1
        params = {"d": cmd.d, "s": cmd.speed, "t": cmd.turn, "seq": self._seq}
        t0 = time.perf_counter()
        ok = self._transport(params)
        if ok:
            self.ping_ms = (time.perf_counter() - t0) * 1000
            self._fails = 0
        else:
            self._fails += 1
        return ok

    def _run(self) -> None:
        last = 0.0
        while not self._stop.is_set():
            self._wake.wait(config.HEARTBEAT_S)
            self._wake.clear()
            with self._lock:
                cmd = self._latest
            if cmd is None:
                continue
            now = time.monotonic()
            changed = cmd != self._sent
            if not changed and now - last < config.HEARTBEAT_S:
                continue
            self._times = [x for x in self._times if now - x < 1.0]
            if cmd.drive and len(self._times) >= config.MAX_REQ_PER_S:
                continue  # Oran sınırı; DUR hiç beklemez
            self._times.append(now)
            try:
                ok = self._send(cmd)
            except Exception:
                ok = False
                self._fails += 1
            if ok:
                self._sent = cmd
            last = now

    def close(self) -> None:
        """Programdan çıkarken: thread'i durdur, araca /stop gönder (FR-12)."""
        self._stop.set()
        self._wake.set()
        for _ in range(3):
            if self.stop_now():
                break  # Olmazsa yine de ESP32 watchdog'u 1 sn içinde durdurur
        self._shutdown()

    def _shutdown(self) -> None:
        self._s.close()


# ---------- USB kablosu ----------
SERIAL_GLOBS = ("/dev/cu.usbserial*", "/dev/cu.SLAB*", "/dev/cu.wchusbserial*", "/dev/ttyUSB*", "COM*")


def find_serial_port() -> str | None:
    import glob
    for g in SERIAL_GLOBS:
        ports = sorted(glob.glob(g))
        if ports:
            return ports[0]
    return None


class SerialCarClient(CarClient):
    """Aynı komutlar USB seri hattından (firmware handleSerial): WiFi gerekmez, gecikme ~3 ms.

    Port açılınca kart bir kez yeniden başlar; open() açılışın bitmesini (@HANDPILOT cevabı) bekler.
    """

    def __init__(self, port: str) -> None:
        super().__init__(f"usb:{port}")
        self.port = port
        self._ser = None
        self._io = threading.Lock()

    def open(self, boot_timeout: float = 40.0) -> SerialCarClient | None:
        import serial
        try:
            ser = serial.Serial()
            ser.port, ser.baudrate, ser.timeout, ser.write_timeout = self.port, 115200, 0.05, 0.5
            ser.dtr = ser.rts = False   # Kartı reset/boot moduna sokmasın
            ser.open()
        except Exception:
            return None
        self._ser = ser
        end = time.monotonic() + boot_timeout
        while time.monotonic() < end:
            if self._ask("P", 0.5, "@HANDPILOT"):
                return self
        self._shutdown()
        return None

    def _ask(self, line: str, timeout: float, want: str = "@") -> str | None:
        if self._ser is None:
            return None
        with self._io:
            try:
                self._ser.reset_input_buffer()
                self._ser.write((line + "\n").encode())
                end = time.monotonic() + timeout
                while time.monotonic() < end:
                    got = self._ser.readline().decode(errors="replace").strip()
                    if got.startswith(want):
                        return got
            except Exception:   # Kablo çekilince termios.error / SerialException / OSError çıkar
                return None
        return None

    def _transport(self, params: dict) -> bool:
        got = self._ask(f"C {params['d']} {params['s']} {params['t']} {params['seq']}", config.HTTP_TIMEOUT_S)
        return bool(got and got.startswith("@OK"))

    def stop_now(self) -> bool:
        return self._ask("S", config.HTTP_TIMEOUT_S) == "@OK 0"

    def status(self) -> dict | None:
        got = self._ask("P", 1.0, "@HANDPILOT")
        if not got:
            return None
        parts = got.split()
        out = {"link": "usb", "vbat": float(parts[1]), "moving": parts[2] == "1"}
        if len(parts) >= 4:
            try:
                out["servo_center"] = int(parts[3])
            except ValueError:
                pass
        return out

    def set_servo_center(self, center: int) -> bool:
        got = self._ask(f"T {int(center)}", config.HTTP_TIMEOUT_S)
        return bool(got and got.startswith("@OK"))

    def center_steering(self) -> bool:
        got = self._ask("O", config.HTTP_TIMEOUT_S)
        return bool(got and got.startswith("@OK"))

    def _shutdown(self) -> None:
        super()._shutdown()
        if self._ser is not None:
            with self._io:
                try:
                    self._ser.close()
                except OSError:
                    pass
            self._ser = None
