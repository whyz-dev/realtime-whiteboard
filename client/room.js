// Room: the room list, joining, and history replays (sync_start … sync_end).
// A replay for any room but the target, such as the one just left, is ignored.
export function createRoom(connection, { listed, changed, replayStarted }) {
  let target = null;
  let replaying = false;
  const room = {
    joined: null, // Set once the target room's replay ends.
    joining: () => target !== null && room.joined === null,
    acceptsStrokes: () => replaying || room.joined !== null,
    join(name) {
      room.leave();
      target = name;
      connection.send("join", { room: name });
    },
    leave() {
      room.joined = target = null;
      replaying = false;
    },
  };
  connection.on({
    rooms: ({ rooms }) => listed(rooms),
    sync_start: ({ room: name }) => {
      replaying = name === target;
      if (replaying) replayStarted();
    },
    sync_end: ({ room: name }) => {
      if (!replaying) return;
      replaying = false;
      room.joined = name;
      changed();
    },
  });
  return room;
}
