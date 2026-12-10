// Canlı sürüş: web_server.py'nin /api uç noktalarını kullanır.
// Kamera ve model sunucuda hep çalışır; bu sayfa yalnızca gösterir ve sürüşü açıp kapatır.
(() => {
  const root = document.querySelector('#live');
  if (!root) return;
  const $ = (id) => document.getElementById(id);
  const el = {
    stream: $('live-stream'), empty: $('live-empty'), emptyTitle: $('live-empty-title'), emptyText: $('live-empty-text'),
    guess: $('live-guess'), guessLabel: $('live-guess-label'), guessPct: $('live-guess-pct'), mode: $('live-mode'), link: $('live-link'), probs: $('live-probs'),
    speed: $('live-speed'), speedVal: $('live-speed-val'), speedDown: $('live-speed-down'), speedUp: $('live-speed-up'),
    servo: $('live-servo'), servoVal: $('live-servo-val'), servoLeft: $('live-servo-left'), servoRight: $('live-servo-right'), center: $('live-center'),
    drive: $('live-drive'), stop: $('live-stop')
  };

  const MODE_TR = { DURUYOR: 'DURUYOR', ILERI: 'İLERİ', GERI: 'GERİ', YERINDE: 'YERİNDE' };
  const TURN_TR = { L: 'SOLA', R: 'SAĞA' };
  const GUESS_TR = { gaz: 'GAZ', geri: 'GERİ', sol: 'SOL', sag: 'SAĞ', yok: 'EL YOK', iki: 'TEK EL' };
  const pct = (v) => `%${Math.round(v * 100)}`;

  let api = null;
  let streaming = false;
  let armed = false;
  let speedDirtyUntil = 0;
  let servoDirtyUntil = 0;

  const post = (path, body = {}) => fetch(path, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body)
  }).catch(() => {});

  function setStream(on) {
    if (on === streaming) return;
    streaming = on;
    if (on) el.stream.src = `/api/stream?t=${Date.now()}`;
    else el.stream.removeAttribute('src');
    el.stream.hidden = !on;
    el.empty.hidden = on;
  }

  function render(s) {
    armed = s.armed;
    root.dataset.armed = String(s.armed);
    setStream(s.camera_ok);
    if (!s.camera_ok) {
      const waiting = s.phase === 'kamera bekleniyor';
      el.emptyTitle.textContent = waiting ? 'Kamera bulunamadı' : 'Kamera açılıyor…';
      el.emptyText.textContent = waiting ? 'Kamera başka bir uygulamada açık olabilir. Kendiliğinden yeniden denenecek.' : '';
    }

    // Büyük tahmin: modelin en yüksek olasılıklı sınıfı, doğrudan
    const top = Object.entries(s.probs || {}).sort((a, b) => b[1] - a[1])[0];
    const guess = s.hand > 1 ? 'iki' : (s.hand === 0 || !top ? 'yok' : top[0]);
    el.guess.dataset.c = guess;
    el.guessLabel.textContent = GUESS_TR[guess];
    el.guessPct.innerHTML = top && s.hand === 1 ? pct(top[1]) : '&nbsp;';

    const turn = s.cmd.speed > 0 && s.cmd.turn !== 'N' ? ` · ${TURN_TR[s.cmd.turn]}` : '';
    el.mode.textContent = MODE_TR[s.cmd.mode] + turn;
    el.mode.dataset.mode = s.cmd.mode;

    if (s.link_ok) {
      el.link.textContent = `${s.car_link === 'usb' ? 'USB kablo' : 'WiFi'} · ${s.ping_ms ?? '—'} ms${s.armed ? '' : ' · sürüş kapalı'}`;
      el.link.dataset.ok = 'true';
    } else {
      el.link.textContent = s.car_search ? 'Araç aranıyor · simülasyon' : 'Araç bağlı değil · simülasyon';
      el.link.dataset.ok = 'false';
    }

    for (const row of el.probs.children) {
      const p = s.probs[row.dataset.c];
      row.querySelector('b').style.transform = `scaleX(${p || 0})`;
      row.querySelector('em').textContent = p == null ? '—' : pct(p);
      row.classList.toggle('is-top', guess === row.dataset.c);
    }

    el.drive.disabled = false;
    el.drive.textContent = s.armed ? 'Sürüş açık' : 'Sürüşü başlat';
    el.drive.classList.toggle('is-on', s.armed);

    const now = Date.now();
    if (el.speed && s.speed != null && now > speedDirtyUntil) {
      el.speed.value = String(s.speed);
      el.speedVal.textContent = `${s.speed} / 255`;
    }
    if (el.servo && s.servo_center != null && now > servoDirtyUntil) {
      el.servo.value = String(s.servo_center);
      el.servoVal.textContent = `${s.servo_center}°`;
    }
  }

  function offline() {
    root.dataset.connected = 'false';
    setStream(false);
    el.drive.disabled = true;
    el.emptyTitle.textContent = 'Sunucu çalışmıyor';
    el.emptyText.innerHTML = 'Proje klasöründe <code>python web_server.py</code> çalıştırıp sayfayı yenile.';
  }

  async function poll() {
    try {
      const r = await fetch('/api/state', { cache: 'no-store' });
      if (!r.ok) throw new Error(r.status);
      const s = await r.json();
      api = true;
      root.dataset.connected = 'true';
      render(s);
    } catch {
      if (api !== false) offline();
      api = false;
    }
    setTimeout(poll, api ? 150 : 3000);
  }

  const stop = () => post('/api/stop');
  el.drive.addEventListener('click', (e) => { e.currentTarget.blur(); post('/api/drive', { on: !armed }); });
  el.stop.addEventListener('click', stop);
  el.stream.addEventListener('error', () => { streaming = false; });

  function updateSpeed(val) {
    const clamped = Math.max(120, Math.min(255, Number(val)));
    speedDirtyUntil = Date.now() + 700;
    el.speed.value = String(clamped);
    el.speedVal.textContent = `${clamped} / 255`;
    post('/api/speed', { speed: clamped });
  }
  function updateServo(val) {
    const clamped = Math.max(60, Math.min(120, Number(val)));
    servoDirtyUntil = Date.now() + 700;
    el.servo.value = String(clamped);
    el.servoVal.textContent = `${clamped}°`;
    post('/api/servo', { center: clamped });
  }
  el.speed?.addEventListener('input', (e) => updateSpeed(e.target.value));
  el.speedDown?.addEventListener('click', () => updateSpeed(Number(el.speed.value) - 10));
  el.speedUp?.addEventListener('click', () => updateSpeed(Number(el.speed.value) + 10));
  el.servo?.addEventListener('input', (e) => updateServo(e.target.value));
  el.servoLeft?.addEventListener('click', () => updateServo(Number(el.servo.value) - 2));
  el.servoRight?.addEventListener('click', () => updateServo(Number(el.servo.value) + 2));
  el.center?.addEventListener('click', () => post('/api/center'));

  document.addEventListener('keydown', (e) => {
    if (e.code !== 'Space' || !armed) return;
    if (['INPUT', 'TEXTAREA'].includes(document.activeElement?.tagName)) return;
    e.preventDefault();
    stop();
  });
  window.addEventListener('pagehide', () => { if (armed) navigator.sendBeacon?.('/api/stop'); });

  poll();
})();
