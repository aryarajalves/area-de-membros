/** Nome do subprotocolo que o backend confirma ao aceitar a conexão do chat. */
export const CHAT_SOCKET_PROTOCOL = 'membros.auth';

/**
 * Abre o WebSocket do chat enviando o token no cabeçalho Sec-WebSocket-Protocol.
 * O token nunca deve ir na URL: endereços ficam gravados nos logs dos servidores.
 */
export function openChatSocket(token) {
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  const url = `${protocol}//${window.location.host}/api/v1/chat/ws`;
  return new WebSocket(url, [CHAT_SOCKET_PROTOCOL, token]);
}
