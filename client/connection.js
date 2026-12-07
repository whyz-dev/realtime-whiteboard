// Connection: the WebSocket and JSON. Each module registers handlers for the
// message types it owns with on(), and sends with send(type, fields).
export function createConnection(url, onClose) {
  const socket = new WebSocket(url);
  const handlers = {};
  const isOpen = () => socket.readyState === WebSocket.OPEN;
  socket.onmessage = ({ data }) => {
    const message = JSON.parse(data);
    handlers[message.type]?.(message);
  };
  socket.onclose = onClose;
  return {
    isOpen,
    on: (owned) => Object.assign(handlers, owned),
    send(type, fields) {
      if (isOpen()) socket.send(JSON.stringify({ type, ...fields }));
    },
  };
}
