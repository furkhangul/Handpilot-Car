import test from 'node:test';
import assert from 'node:assert/strict';
import { decodeLiveSnapshot, previewSnapshot, visualState } from '../simulation-state.mjs';

const live = () => ({
  camera_ok: true, armed: true, link_ok: true, fps: 23.5, ping_ms: 42,
  label: 'gaz', confidence: 0.91,
  cmd: { d: 1, speed: 180, turn: 'N', mode: 'ILERI', reason: 'fist_confirmed' }
});

test('preview does not share or mutate live state', () => {
  const original = decodeLiveSnapshot(live(), 1000);
  const preview = previewSnapshot('linkLost', 1100);
  assert.equal(preview.source, 'preview');
  assert.equal(preview.command.speed, 0);
  assert.equal(original.command.speed, 180);
  assert.equal(original.linkOk, true);
});

test('virtual hand steering follows the latched direction and cannot start a stopped car', () => {
  assert.equal(previewSnapshot('left', 1000, 0).command.speed, 0);
  assert.equal(previewSnapshot('left', 1000, 1).command.d, 1);
  assert.equal(previewSnapshot('left', 1000, 1).command.turn, 'L');
  assert.equal(previewSnapshot('right', 1000, -1).command.d, -1);
  assert.equal(previewSnapshot('right', 1000, -1).command.speed, 150);
  assert.equal(previewSnapshot('handLost', 1000, 1).command.speed, 0);
});

test('live decoder validates command shape and rejects contradictory states', () => {
  assert.equal(decodeLiveSnapshot(live()).command.mode, 'ILERI');
  assert.throws(() => decodeLiveSnapshot({ ...live(), cmd: { d: 1, speed: 180, turn: 'N', mode: 'DURUYOR' } }));
  assert.throws(() => decodeLiveSnapshot({ ...live(), link_ok: 'true' }));
  assert.throws(() => decodeLiveSnapshot(null));
});

test('stale data cannot animate a new movement', () => {
  const snap = decodeLiveSnapshot(live(), 1000);
  assert.equal(visualState(snap, 1200).motion, 'commanded');
  assert.equal(visualState(snap, 3101).motion, 'stopped-command');
  assert.equal(visualState(snap, 3101).wheelRate, 0);
});

test('the visual state never claims measured motion', () => {
  const snap = decodeLiveSnapshot(live());
  assert.equal(snap.physicalMotion, null);
  assert.equal(visualState(snap).motion, 'commanded');
  assert.equal(visualState(null).commandText, 'BİLİNMİYOR');
});
