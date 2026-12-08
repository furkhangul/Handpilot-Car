// Pure, testable interpretation of HandPilot's existing /api/state response.
const MODES = new Set(['DURUYOR', 'ILERI', 'GERI', 'YERINDE']);
const TURNS = new Set(['N', 'L', 'R']);
const GESTURES = new Set(['gaz', 'geri', 'sol', 'sag', 'yok', 'iki', 'diger']);

export const SCENARIOS = Object.freeze({
  stop: { title: 'DUR', gesture: 'yok', command: { d: 0, speed: 0, turn: 'N', mode: 'DURUYOR' }, link: true },
  forward: { title: 'İLERİ', gesture: 'gaz', command: { d: 1, speed: 180, turn: 'N', mode: 'ILERI' }, link: true },
  reverse: { title: 'GERİ', gesture: 'geri', command: { d: -1, speed: 150, turn: 'N', mode: 'GERI' }, link: true },
  left: { title: 'SOLA KAVİS', gesture: 'sol', command: { d: 0, speed: 0, turn: 'N', mode: 'DURUYOR' }, link: true },
  right: { title: 'SAĞA KAVİS', gesture: 'sag', command: { d: 0, speed: 0, turn: 'N', mode: 'DURUYOR' }, link: true },
  handLost: { title: 'EL KAYBI', gesture: 'yok', command: { d: 0, speed: 0, turn: 'N', mode: 'DURUYOR' }, link: true, fault: 'El bulunamadı; durma senaryosu' },
  linkLost: { title: 'BAĞLANTI KAYBI', gesture: 'gaz', command: { d: 0, speed: 0, turn: 'N', mode: 'DURUYOR' }, link: false, fault: 'ESP32 bağlantısı yok; durma senaryosu' }
});

export function previewSnapshot(key, now = Date.now(), driveDirection = 0) {
  const s = SCENARIOS[key];
  if (!s) throw new RangeError(`Bilinmeyen senaryo: ${key}`);
  if (![-1, 0, 1].includes(driveDirection)) throw new RangeError('Geçersiz sürüş yönü');
  const steering = key === 'left' || key === 'right';
  const command = steering && driveDirection !== 0
    ? { d: driveDirection, speed: driveDirection === 1 ? 180 : 150,
        turn: key === 'left' ? 'L' : 'R', mode: driveDirection === 1 ? 'ILERI' : 'GERI' }
    : { ...s.command };
  return {
    source: 'preview', receivedAt: now, cameraOk: true, armed: true,
    linkOk: s.link, pingMs: null, fps: null, gesture: s.gesture,
    confidence: null, command,
    fault: steering && driveDirection === 0 ? 'Yön işareti algılandı; hareket için önce yumruk veya açık avuç seçin.' : s.fault || null,
    physicalMotion: null, scenario: s.title
  };
}

export function decodeLiveSnapshot(raw, now = Date.now()) {
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) throw new TypeError('Yanıt nesne değil');
  const c = raw.cmd;
  if (!c || typeof c !== 'object' || !MODES.has(c.mode) || !TURNS.has(c.turn) ||
      !Number.isInteger(c.d) || ![-1, 0, 1].includes(c.d) ||
      !Number.isInteger(c.speed) || c.speed < 0 || c.speed > 255 ||
      typeof raw.armed !== 'boolean' || typeof raw.link_ok !== 'boolean' ||
      typeof raw.camera_ok !== 'boolean') throw new TypeError('Geçersiz /api/state alanı');
  if ((c.speed === 0) !== (c.mode === 'DURUYOR') ||
      (c.mode === 'ILERI' && c.d !== 1) ||
      (c.mode === 'GERI' && c.d !== -1) ||
      (c.mode === 'YERINDE' && c.d !== 0)) throw new TypeError('Çelişkili araç komutu');
  const label = typeof raw.label === 'string' ? raw.label : 'yok';
  const gesture = GESTURES.has(label) ? label : 'diger';
  return {
    source: 'live', receivedAt: now, cameraOk: raw.camera_ok, armed: raw.armed,
    linkOk: raw.link_ok,
    pingMs: Number.isFinite(raw.ping_ms) && raw.ping_ms >= 0 ? raw.ping_ms : null,
    fps: Number.isFinite(raw.fps) && raw.fps >= 0 ? raw.fps : null,
    gesture, confidence: Number.isFinite(raw.confidence) && raw.confidence >= 0 && raw.confidence <= 1 ? raw.confidence : null,
    command: { d: c.d, speed: c.speed, turn: c.turn, mode: c.mode, reason: typeof c.reason === 'string' ? c.reason : '' },
    fault: null, physicalMotion: null, scenario: null
  };
}

export function visualState(snapshot, now = Date.now()) {
  if (!snapshot) return {
    source: 'unknown', freshness: 'unknown', status: 'VERİ BEKLENİYOR', motion: 'unknown',
    commandText: 'BİLİNMİYOR', speed: null, turn: 'N', wheelRate: 0, link: 'BİLİNMİYOR'
  };
  const freshness = snapshot.source === 'preview' ? 'simulated' : now - snapshot.receivedAt > 2000 ? 'stale' : 'fresh';
  const usable = freshness === 'fresh' || freshness === 'simulated';
  const c = snapshot.command;
  const movingCommand = usable && c.speed > 0;
  const direction = c.mode === 'ILERI' ? 'İLERİ' : c.mode === 'GERI' ? 'GERİ' : c.mode === 'YERINDE' ? 'YERİNDE DÖNÜŞ' : 'DUR';
  const turn = c.turn === 'L' ? ' · SOL' : c.turn === 'R' ? ' · SAĞ' : '';
  return {
    source: snapshot.source, freshness,
    status: snapshot.fault ? 'UYARI' : freshness === 'stale' ? 'ESKİ VERİ' : snapshot.source === 'preview' ? 'SENTETİK SENARYO' : 'SUNUCU VERİSİ',
    motion: movingCommand ? 'commanded' : 'stopped-command',
    commandText: usable ? direction + (movingCommand ? turn : '') : 'GÜNCEL KOMUT YOK',
    speed: usable ? c.speed : null, turn: usable ? c.turn : 'N',
    wheelRate: movingCommand ? (c.d < 0 ? -1 : 1) * c.speed / 45 : 0,
    link: snapshot.source === 'preview' ? (snapshot.linkOk ? 'SENTETİK BAĞLI' : 'SENTETİK KOPUK') :
      snapshot.linkOk ? 'SUNUCUYA GÖRE BAĞLI' : 'SUNUCUYA GÖRE BAĞLI DEĞİL'
  };
}
