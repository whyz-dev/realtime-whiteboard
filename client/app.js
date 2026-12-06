// Team: TODO add names. Planned split: browser/canvas and server/networking.
const drawing = document.querySelector('#drawing').getContext('2d');
const preview = document.querySelector('#preview');
const previewInk = preview.getContext('2d');
const roomPicker = document.querySelector('#room');
const brushColor = document.querySelector('#color');
const brushWidth = document.querySelector('#width');
const widthValue = document.querySelector('#width-value');
const eraser = document.querySelector('#eraser');
const undo = document.querySelector('#undo');
const redo = document.querySelector('#redo');
const statusLabel = document.querySelector('#status');
const wsProtocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
const socket = new WebSocket(`${wsProtocol}//${location.host}/ws`);
const MAX_BATCH_POINTS = 256; // See docs/PROTOCOL.md.
const MAX_STROKE_POINTS = 4096;
const PREVIEW_INTERVAL_MS = 34; // At most about 30 updates per second.

let room = null;
let joining = false;
let replaying = false;
let incomingStroke = null;
const remotePreviews = new Map(); // preview_id -> points and brush settings
let draft = null;
let previewTimer = null;

function send(message) {
  if (socket.readyState === WebSocket.OPEN) socket.send(JSON.stringify(message));
}

function sendStroke(points, color, width) {
  if (points.length <= MAX_BATCH_POINTS) {
    send({ type: 'stroke', points, color, width });
    return;
  }
  send({ type: 'stroke_begin', color, width });
  for (let start = 0; start < points.length; start += MAX_BATCH_POINTS) {
    send({ type: 'stroke_points', points: points.slice(start, start + MAX_BATCH_POINTS) });
  }
  send({ type: 'stroke_end' });
}

function showStroke(stroke) {
  if (!replaying && room === null) return;
  paintStroke(drawing, stroke);
  if (remotePreviews.delete(stroke.preview_id)) paintPreviews();
}

function updateControls() {
  const connected = socket.readyState === WebSocket.OPEN;
  roomPicker.disabled = !connected || joining || roomPicker.options.length < 2;
  undo.disabled = redo.disabled = !connected || room === null;
}

roomPicker.addEventListener('change', () => {
  room = null;
  joining = true;
  replaying = false;
  incomingStroke = null;
  remotePreviews.clear();
  clearDraft();
  updateControls();
  statusLabel.textContent = `Joining ${roomPicker.value}…`;
  send({ type: 'join', room: roomPicker.value });
});
function updateWidthValue() {
  widthValue.value = `${brushWidth.value} px`;
}
brushWidth.addEventListener('input', updateWidthValue);
window.addEventListener('pageshow', () => requestAnimationFrame(updateWidthValue));
eraser.addEventListener('click', () => {
  eraser.setAttribute('aria-pressed', String(eraser.getAttribute('aria-pressed') !== 'true'));
});
undo.addEventListener('click', () => send({ type: 'undo' }));
redo.addEventListener('click', () => send({ type: 'redo' }));

socket.addEventListener('close', () => {
  room = null;
  incomingStroke = null;
  remotePreviews.clear();
  clearDraft();
  updateControls();
  statusLabel.textContent = 'Disconnected. Reload to reconnect.';
});
socket.addEventListener('message', ({ data }) => {
  const event = JSON.parse(data);
  switch (event.type) {
    case 'rooms':
      for (const name of event.rooms) roomPicker.add(new Option(name, name));
      roomPicker.value = ''; // A new connection has not joined a room.
      statusLabel.textContent = 'Select a room.';
      updateControls();
      break;
    case 'sync_start':
      // A history replay from the previous room can arrive during a switch.
      replaying = event.room === roomPicker.value;
      if (replaying) clear(drawing);
      break;
    case 'stroke':
      showStroke(event);
      break;
    case 'stroke_begin':
      incomingStroke = replaying || room !== null ? { ...event, points: [] } : null;
      break;
    case 'stroke_points':
      incomingStroke?.points.push(...event.points);
      break;
    case 'stroke_end':
      if (incomingStroke) showStroke(incomingStroke);
      incomingStroke = null;
      break;
    case 'preview_start':
      if (room !== null) {
        remotePreviews.set(event.preview_id, { points: [], color: event.color, width: event.width });
      }
      break;
    case 'preview_points': {
      // A tab that joined mid-drag did not see preview_start for this ID.
      const stroke = remotePreviews.get(event.preview_id);
      if (stroke && stroke.points.length < MAX_STROKE_POINTS) {
        stroke.points.push(...event.points.slice(0, MAX_STROKE_POINTS - stroke.points.length));
        paintPreviews();
      }
      break;
    }
    case 'preview_end':
      if (remotePreviews.delete(event.preview_id)) paintPreviews();
      break;
    case 'sync_end':
      if (!replaying) break;
      replaying = false;
      joining = false;
      room = event.room;
      statusLabel.textContent = `Connected: ${room}`;
      updateControls();
      break;
  }
});

function clear(ctx) {
  ctx.clearRect(0, 0, ctx.canvas.width, ctx.canvas.height);
}

function paintStroke(ctx, { points, color, width }) {
  ctx.beginPath();
  ctx.strokeStyle = color;
  ctx.lineWidth = width;
  ctx.lineCap = ctx.lineJoin = 'round';
  ctx.moveTo(...points[0]);
  for (let i = 1; i < points.length; i++) ctx.lineTo(...points[i]);
  ctx.stroke();
}

function paintPreviews() {
  clear(previewInk);
  for (const stroke of remotePreviews.values()) {
    if (stroke.points.length > 1) paintStroke(previewInk, stroke);
  }
  if (!draft) return;
  if (draft.erasing) paintEraserGuide();
  else if (draft.points.length > 1) paintStroke(previewInk, draft);
}

function paintEraserGuide() {
  const { points, width } = draft;
  const color = '#64748b80';
  if (points.length > 1) {
    paintStroke(previewInk, { points, width, color });
  } else {
    previewInk.beginPath();
    previewInk.arc(...points[0], width / 2, 0, 2 * Math.PI);
    previewInk.fillStyle = color;
    previewInk.fill();
  }
}

function canvasPoint(event) {
  const rect = preview.getBoundingClientRect();
  const x = Math.floor((event.clientX - rect.left) * preview.width / rect.width);
  const y = Math.floor((event.clientY - rect.top) * preview.height / rect.height);
  return [
    Math.max(0, Math.min(preview.width - 1, x)),
    Math.max(0, Math.min(preview.height - 1, y)),
  ];
}

function appendPoint(point) {
  const previous = draft.points[draft.points.length - 1];
  if (point[0] === previous[0] && point[1] === previous[1]) return false;
  if (!draft.erasing && draft.points.length === MAX_STROKE_POINTS) {
    clearDraft();
    send({ type: 'preview_end' });
    statusLabel.textContent = 'Stroke too long. Try a shorter drag.';
    return false;
  }
  draft.points.push(point);
  if (draft.erasing && draft.points.length > MAX_BATCH_POINTS) {
    // Thin a long eraser path while retaining its first and most recent points.
    draft.points = draft.points.filter((_, index) => index % 2 === 0);
  }
  return true;
}

function schedulePreview() {
  if (previewTimer !== null) return;
  previewTimer = setTimeout(() => {
    previewTimer = null;
    const { points, previewSent } = draft;
    const batch = points.slice(previewSent, previewSent + MAX_BATCH_POINTS);
    send({ type: 'preview_points', points: batch });
    draft.previewSent += batch.length;
    if (draft.previewSent < points.length) schedulePreview();
  }, PREVIEW_INTERVAL_MS);
}

function clearDraft() {
  clearTimeout(previewTimer);
  previewTimer = null;
  draft = null;
  paintPreviews();
}

preview.addEventListener('pointerdown', (event) => {
  if (room === null || draft !== null || event.button !== 0) return;
  statusLabel.textContent = `Connected: ${room}`;
  draft = {
    pointerId: event.pointerId,
    points: [canvasPoint(event)],
    previewSent: 0,
    color: brushColor.value,
    width: brushWidth.valueAsNumber,
    erasing: eraser.getAttribute('aria-pressed') === 'true',
  };
  preview.setPointerCapture(event.pointerId);
  if (draft.erasing) paintPreviews();
  else send({ type: 'preview_start', color: draft.color, width: draft.width });
});
preview.addEventListener('pointermove', (event) => {
  if (event.pointerId !== draft?.pointerId || !appendPoint(canvasPoint(event))) return;
  paintPreviews();
  if (!draft.erasing) schedulePreview();
});
preview.addEventListener('pointerup', (event) => {
  if (event.pointerId !== draft?.pointerId) return;
  appendPoint(canvasPoint(event));
  if (!draft) return; // The final point may have exceeded the stroke limit.
  const { points, color, width, erasing } = draft;
  clearDraft();
  if (erasing) send({ type: 'erase', points, width });
  else if (points.length > 1) sendStroke(points, color, width);
  else send({ type: 'preview_end' });
});
for (const name of ['pointercancel', 'lostpointercapture']) {
  preview.addEventListener(name, (event) => {
    if (event.pointerId !== draft?.pointerId) return;
    if (!draft.erasing) send({ type: 'preview_end' });
    clearDraft();
  });
}
