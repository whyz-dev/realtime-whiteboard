// Team: TODO add names. Planned split: browser/canvas and server/networking.
const canvas = document.querySelector('canvas');
const ctx = canvas.getContext('2d');
const statusLabel = document.querySelector('#status');
const wsProtocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
const socket = new WebSocket(`${wsProtocol}//${location.host}/ws`);
let pointerId = null;
let previous;

socket.addEventListener('open', () => { statusLabel.textContent = 'Connected'; });
socket.addEventListener('close', () => {
  statusLabel.textContent = 'Disconnected. Reload to reconnect.';
});
socket.addEventListener('message', ({ data }) => {
  const event = JSON.parse(data);
  if (event.type !== 'draw') return;
  // Render only the server's broadcast, including our own strokes.
  ctx.beginPath();
  ctx.strokeStyle = event.color;
  ctx.lineWidth = event.width;
  ctx.lineCap = 'round';
  ctx.moveTo(event.x1, event.y1);
  ctx.lineTo(event.x2, event.y2);
  ctx.stroke();
});

function canvasPoint(event) {
  const rect = canvas.getBoundingClientRect();
  const x = Math.floor((event.clientX - rect.left) * canvas.width / rect.width);
  const y = Math.floor((event.clientY - rect.top) * canvas.height / rect.height);
  return {
    x: Math.max(0, Math.min(canvas.width - 1, x)),
    y: Math.max(0, Math.min(canvas.height - 1, y)),
  };
}

canvas.addEventListener('pointerdown', (event) => {
  if (event.button !== 0 || pointerId !== null || socket.readyState !== WebSocket.OPEN) return;
  pointerId = event.pointerId;
  previous = canvasPoint(event);
  canvas.setPointerCapture(pointerId);
});
canvas.addEventListener('pointermove', (event) => {
  if (event.pointerId !== pointerId || socket.readyState !== WebSocket.OPEN) return;
  const next = canvasPoint(event);
  if (next.x === previous.x && next.y === previous.y) return;
  socket.send(JSON.stringify({
    type: 'draw', x1: previous.x, y1: previous.y, x2: next.x, y2: next.y,
    color: '#000000', width: 3,
  }));
  previous = next;
});
function stopDrawing(event) {
  if (event.pointerId === pointerId) pointerId = null;
}
for (const name of ['pointerup', 'pointercancel', 'lostpointercapture']) {
  canvas.addEventListener(name, stopDrawing);
}
