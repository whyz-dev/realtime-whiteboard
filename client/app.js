// App: page elements and event handling.
import { createConnection } from "./connection.js";
import { createRoom } from "./room.js";
import { createStroke } from "./stroke.js";

// Page elements.
const $ = (selector) => document.querySelector(selector);
const picker = $("#room");
const color = $("#color");
const width = $("#width");
const widthValue = $("#width-value");
const eraser = $("#eraser");
const undo = $("#undo");
const redo = $("#redo");
const status = $("#status");
const preview = $("#preview");

// Modules: the connection, and the room and stroke parts that use it.
const scheme = location.protocol === "https:" ? "wss:" : "ws:";
const connection = createConnection(`${scheme}//${location.host}/ws`, () => {
  room.leave();
  stroke.reset();
  update();
});
const room = createRoom(connection, {
  listed(names) {
    for (const name of names) picker.add(new Option(name, name));
    picker.value = ""; // A new connection has not joined a room.
    update();
  },
  changed: update,
  replayStarted: () => stroke.clear(),
});
const stroke = createStroke(connection, room, $("#drawing"), preview);

// Status line and which controls are enabled, from the current state.
function update() {
  const open = connection.isOpen();
  status.textContent = !open
    ? "Disconnected. Reload to reconnect."
    : room.joined
      ? `Connected: ${room.joined}`
      : room.joining()
        ? `Joining ${picker.value}…`
        : "Select a room.";
  picker.disabled = !open || room.joining() || picker.options.length < 2;
  undo.disabled = redo.disabled = !open || !room.joined;
}

// Helpers for the toolbar and drawing events below.
const showWidth = () => (widthValue.value = `${width.value} px`);
const erasing = () => eraser.getAttribute("aria-pressed") === "true";
const tooLong = () =>
  (status.textContent = "Stroke too long. Try a shorter drag.");

// Toolbar events.
picker.onchange = () => {
  room.join(picker.value);
  stroke.reset();
  update();
};
width.oninput = showWidth;
addEventListener("pageshow", () => requestAnimationFrame(showWidth));
eraser.onclick = () => eraser.setAttribute("aria-pressed", !erasing());
undo.onclick = () => connection.send("undo");
redo.onclick = () => connection.send("redo");

// Drawing events on the board, passed on to the stroke part.
preview.onpointerdown = (event) => {
  const brush = {
    color: color.value,
    width: width.valueAsNumber,
    erasing: erasing(),
  };
  if (event.button === 0 && stroke.begin(event, brush)) update();
};
preview.onpointermove = (event) => stroke.move(event) || tooLong();
preview.onpointerup = (event) => stroke.end(event) || tooLong();
preview.onpointercancel = preview.onlostpointercapture = (event) =>
  stroke.cancel(event);
