// Stroke: strokes from pointer to wire to canvas. The drawing canvas holds
// finished strokes; the preview canvas holds this tab's draft and other
// people's live previews. A draft goes out as preview points about 30 times
// a second, then as one stroke, or as stroke_begin, stroke_points, stroke_end.
const MAX_BATCH = 256; // See docs/PROTOCOL.md.
const MAX_POINTS = 4096;
const PREVIEW_MS = 34;
const ERASER_COLOR = "#64748b80";

export function createStroke(connection, room, drawingCanvas, previewCanvas) {
  const drawing = drawingCanvas.getContext("2d");
  const overlay = previewCanvas.getContext("2d");
  const previews = new Map(); // preview_id -> { points, color, width }
  let incoming = null; // A long stroke still arriving in chunks.
  let draft = null; // { pointerId, points, sent, color, width, erasing }
  let timer = null;
  const send = connection.send;

  function redraw() {
    clear(overlay);
    for (const preview of previews.values()) paint(overlay, preview);
    if (draft?.erasing) paint(overlay, { ...draft, color: ERASER_COLOR }, true);
    else if (draft) paint(overlay, draft);
  }

  function add(stroke) {
    if (!room.acceptsStrokes()) return;
    paint(drawing, stroke);
    if (previews.delete(stroke.preview_id)) redraw();
  }

  function discard(cancel = false) {
    if (cancel && !draft.erasing) send("preview_end");
    clearTimeout(timer);
    timer = draft = null;
    redraw();
  }

  function sendPreviewSoon() {
    timer ??= setTimeout(() => {
      timer = null;
      const points = draft.points.slice(draft.sent, draft.sent + MAX_BATCH);
      send("preview_points", { points });
      draft.sent += points.length;
      if (draft.sent < draft.points.length) sendPreviewSoon();
    }, PREVIEW_MS);
  }

  // The canvas pixel under a pointer event, clamped to the board.
  function pointAt({ clientX, clientY }) {
    const { left, top, width, height } = previewCanvas.getBoundingClientRect();
    const scale = (v, size, max) => Math.floor((v * max) / size);
    const clamp = (v, max) => Math.max(0, Math.min(max - 1, v));
    const { width: w, height: h } = previewCanvas;
    return [
      clamp(scale(clientX - left, width, w), w),
      clamp(scale(clientY - top, height, h), h),
    ];
  }

  // Previews are never replayed, so they count only in a joined room.
  const live = (handle) => (message) => room.joined && handle(message);
  connection.on({
    stroke: add,
    stroke_begin: (message) => (incoming = { ...message, points: [] }),
    stroke_points: ({ points }) => incoming?.points.push(...points),
    stroke_end() {
      if (incoming) add(incoming);
      incoming = null;
    },
    preview_start: live((message) => {
      previews.set(message.preview_id, { ...message, points: [] });
    }),
    preview_points: live(({ preview_id, points }) => {
      // Missing when this tab joined in the middle of the drag.
      const preview = previews.get(preview_id);
      if (!preview) return;
      const space = MAX_POINTS - preview.points.length;
      preview.points.push(...points.slice(0, space));
      redraw();
    }),
    preview_end: live(({ preview_id }) => {
      if (previews.delete(preview_id)) redraw();
    }),
  });

  const owns = (event) => event.pointerId === draft?.pointerId;
  const stroke = {
    clear: () => clear(drawing),
    // Drops everything from the room being left.
    reset() {
      incoming = null;
      previews.clear();
      discard();
    },
    // Returns true if a draft started.
    begin(event, brush) {
      if (!room.joined || draft) return false;
      const { pointerId } = event;
      draft = { pointerId, points: [pointAt(event)], sent: 0, ...brush };
      previewCanvas.setPointerCapture(pointerId);
      if (!brush.erasing) {
        send("preview_start", { color: brush.color, width: brush.width });
        sendPreviewSoon();
      }
      redraw();
      return true;
    },
    // Returns false if the draft was dropped for being too long.
    move(event) {
      if (!owns(event)) return true;
      const [x, y] = pointAt(event);
      const [lastX, lastY] = draft.points.at(-1);
      if (x === lastX && y === lastY) return true;
      if (!draft.erasing && draft.points.length === MAX_POINTS) {
        discard(true);
        return false;
      }
      draft.points.push([x, y]);
      if (!draft.erasing) sendPreviewSoon();
      // Thin a long eraser path, keeping its first point.
      else if (draft.points.length > MAX_BATCH) {
        draft.points = draft.points.filter((_, i) => i % 2 === 0);
      }
      redraw();
      return true;
    },
    // Returns false if the draft was dropped for being too long.
    end(event) {
      if (!owns(event)) return true;
      if (!stroke.move(event)) return false;
      const { points, color, width, erasing } = draft;
      discard();
      if (erasing) send("erase", { points, width });
      else if (points.length < 2) send("preview_end");
      else if (points.length <= MAX_BATCH) {
        send("stroke", { points, color, width });
      } else {
        send("stroke_begin", { color, width });
        for (let i = 0; i < points.length; i += MAX_BATCH) {
          send("stroke_points", { points: points.slice(i, i + MAX_BATCH) });
        }
        send("stroke_end");
      }
      return true;
    },
    cancel: (event) => owns(event) && discard(true),
  };
  return stroke;
}

function clear(ctx) {
  ctx.clearRect(0, 0, ctx.canvas.width, ctx.canvas.height);
}

// With dot, a single point is drawn as a dot (where the eraser starts).
function paint(ctx, { points, color, width }, dot = false) {
  ctx.beginPath();
  if (dot && points.length === 1) {
    ctx.arc(...points[0], width / 2, 0, 2 * Math.PI);
    ctx.fillStyle = color;
    return ctx.fill();
  }
  if (points.length < 2) return;
  ctx.strokeStyle = color;
  ctx.lineWidth = width;
  ctx.lineCap = ctx.lineJoin = "round";
  ctx.moveTo(...points[0]);
  for (const point of points.slice(1)) ctx.lineTo(...point);
  ctx.stroke();
}
