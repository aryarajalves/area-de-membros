import { describe, it, expect, vi, afterEach } from 'vitest';

import { CHAT_SOCKET_PROTOCOL, openChatSocket } from './chatSocketConnection';

describe('openChatSocket', () => {
  afterEach(() => vi.unstubAllGlobals());

  it('envia o token no subprotocolo e nunca na URL', () => {
    const calls = [];
    vi.stubGlobal('WebSocket', class {
      constructor(...args) {
        calls.push(args);
      }
    });

    openChatSocket('aaa.bbb.ccc');

    expect(calls).toEqual([
      [`ws://${window.location.host}/api/v1/chat/ws`, [CHAT_SOCKET_PROTOCOL, 'aaa.bbb.ccc']],
    ]);
  });
});
