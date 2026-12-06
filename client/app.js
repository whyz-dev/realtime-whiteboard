// Team: TODO add names. Planned split: browser/canvas and server/networking.
const drawing = document.querySelector('#drawing').getContext('2d');
const preview = document.querySelector('#preview');
const draftInk = preview.getContext('2d');
const roomPicker = document.querySelector('#room');
const undo = document.querySelector('#undo');
const redo = document.querySelector('#redo');
const statusLabel = document.querySelector('#status');
const wsProtocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
const socket = new WebSocket(`${wsProtocol}//${location.host}/ws`);
const MAX_STROKE_POINTS = 256; // See docs/PROTOCOL.md.

let room = null;
let joining = false;
let replaying = false;
const strokes = []; // Visible strokes confirmed by the server.
let draft = null;

function send(message) {
  if (socket.readyState === WebSocket.OPEN) socket.send(JSON.stringify(message));
}

function updateControls() {
  const connected = socket.readyState === WebSocket.OPEN;
  roomPicker.disabled = !connected || joining || roomPicker.options.length < 2;
  undo.disabled = redo.disabled = !connected || room === null;
}

roomPicker.addEventListener('change', () => {
  room = null;
  joining = true;
  cancelDraft();
  updateControls();
  statusLabel.textContent = `Joining ${roomPicker.value}…`;
  send({ type: 'join', room: roomPicker.value });
});
undo.addEventListener('click', () => send({ type: 'undo' }));
redo.addEventListener('click', () => send({ type: 'redo' }));

socket.addEventListener('close', () => {
  room = null;
  cancelDraft();
  updateControls();
  statusLabel.textContent = 'Disconnected. Reload to reconnect.';
});
socket.addEventListener('message', ({ data }) => {
  const event = JSON.parse(data);
  switch (event.type) {
    case 'rooms':
      for (const name of event.rooms) roomPicker.add(new Option(name, name));
      statusLabel.textContent = 'Select a room.';
      updateControls();
      break;
    case 'sync_start':
      replaying = true;
      strokes.length = 0;
      clear(drawing);
      break;
    case 'stroke':
      // While waiting for sync_start, ignore events from the old room.
      if (replaying || room !== null) {
        strokes.push(event);
        paintStroke(drawing, event);
      }
      break;
    case 'sync_end':
      replaying = false;
      joining = false;
      room = event.room;
      statusLabel.textContent = `Connected: ${room}`;
      updateControls();
      break;
    case 'undo':
      if (room !== null) {
        strokes.pop();
        clear(drawing);
        for (const stroke of strokes) paintStroke(drawing, stroke);
      }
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
  if (point[0] === previous[0] && point[1] === previous[1]) return;
  draft.points.push(point);
  if (draft.points.length > MAX_STROKE_POINTS) {
    // Thin a long drag while retaining its first and most recent points.
    draft.points = draft.points.filter((_, index) => index % 2 === 0);
  }
}

function cancelDraft() {
  draft = null;
  clear(draftInk);
}

preview.addEventListener('pointerdown', (event) => {
  if (room === null || draft !== null || event.button !== 0) return;
  draft = { pointerId: event.pointerId, points: [canvasPoint(event)], color: '#000000', width: 3 };
  preview.setPointerCapture(event.pointerId);
});
preview.addEventListener('pointermove', (event) => {
  if (event.pointerId !== draft?.pointerId) return;
  appendPoint(canvasPoint(event));
  clear(draftInk);
  paintStroke(draftInk, draft);
});
preview.addEventListener('pointerup', (event) => {
  if (event.pointerId !== draft?.pointerId) return;
  appendPoint(canvasPoint(event));
  const { points, color, width } = draft;
  cancelDraft();
  if (points.length > 1) send({ type: 'stroke', points, color, width });
});
for (const name of ['pointercancel', 'lostpointercapture']) {
  preview.addEventListener(name, (event) => {
    if (event.pointerId === draft?.pointerId) cancelDraft();
  });
}
