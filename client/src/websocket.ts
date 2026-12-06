/**
 * WebSocket transport.
 *
 * URL is always derived from window.location: works unchanged on localhost,
 * a cloudflared URL or a public domain. The first frame is always `init`.
 */

import type { Anchor, ErrorMessage, IMUSample, PositionMessage, ServerMessage } from './types';

const MAX_QUEUE_AGE_MS = 5000;
const BASE_RETRY_MS = 500;
const MAX_RETRY_MS = 15000;

interface Callbacks {
  onPosition: (position: PositionMessage) => void;
  onError: (message: ErrorMessage) => void;
  onStatus: (status: string) => void;
}

interface QueuedBatch {
  createdAt: number;
  samples: IMUSample[];
}

export class PDRSocket {
  private socket: WebSocket | null = null;
  private sessionId = '';
  private anchor: Anchor | null = null;
  private queue: QueuedBatch[] = [];
  private retry = 0;
  private manualClose = false;
  private retryTimer: number | null = null;
  private readonly callbacks: Callbacks;

  constructor(callbacks: Callbacks) {
    this.callbacks = callbacks;
  }

  get connected(): boolean {
    return this.socket?.readyState === WebSocket.OPEN;
  }

  async connect(sessionId: string, anchor: Anchor): Promise<void> {
    this.sessionId = sessionId;
    this.anchor = anchor;
    this.manualClose = false;
    await this.open();
  }

  sendBatch(samples: IMUSample[]): void {
    if (samples.length === 0) return;
    if (this.connected) {
      this.send({ type: 'imu_batch', samples });
      return;
    }
    const now = Date.now();
    this.queue = this.queue.filter((item) => now - item.createdAt <= MAX_QUEUE_AGE_MS);
    this.queue.push({ createdAt: now, samples });
  }

  sendControl(type: 'start' | 'stop' | 'reset'): void {
    if (this.connected) this.send({ type });
  }

  close(sendReset = false): void {
    this.manualClose = true;
    if (this.retryTimer !== null) {
      window.clearTimeout(this.retryTimer);
      this.retryTimer = null;
    }
    if (sendReset) this.sendControl('reset');
    this.socket?.close();
    this.socket = null;
    this.queue = [];
  }

  private open(): Promise<void> {
    return new Promise((resolve, reject) => {
      const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
      const url = `${proto}//${window.location.host}/ws/${encodeURIComponent(this.sessionId)}`;
      const socket = new WebSocket(url);
      this.socket = socket;
      let opened = false;

      socket.onopen = () => {
        opened = true;
        this.retry = 0;
        this.callbacks.onStatus('Соединение установлено');
        this.send({ type: 'init', session_id: this.sessionId, anchor: this.anchor });
        this.send({ type: 'start' });
        this.flushQueue();
        resolve();
      };

      socket.onmessage = (event) => {
        let message: ServerMessage;
        try {
          message = JSON.parse(String(event.data)) as ServerMessage;
        } catch {
          return;
        }
        if (message.type === 'position') {
          this.callbacks.onPosition(message);
        } else if (message.type === 'error') {
          this.callbacks.onError(message);
        }
      };

      socket.onerror = () => {
        if (!opened) reject(new Error('Не удалось подключиться к серверу.'));
      };

      socket.onclose = () => {
        if (this.socket === socket) this.socket = null;
        if (this.manualClose) return;
        this.callbacks.onStatus('Соединение потеряно, переподключение…');
        if (!opened) reject(new Error('Соединение закрыто до установки.'));
        this.scheduleReconnect();
      };
    });
  }

  private scheduleReconnect(): void {
    if (this.manualClose || this.retryTimer !== null || !this.anchor) return;
    const delay = Math.min(MAX_RETRY_MS, BASE_RETRY_MS * 2 ** this.retry);
    this.retry += 1;
    this.retryTimer = window.setTimeout(async () => {
      this.retryTimer = null;
      try {
        await this.open();
      } catch {
        this.scheduleReconnect();
      }
    }, delay);
  }

  private flushQueue(): void {
    const now = Date.now();
    this.queue = this.queue.filter((item) => now - item.createdAt <= MAX_QUEUE_AGE_MS);
    for (const item of this.queue) {
      this.send({ type: 'imu_batch', samples: item.samples });
    }
    this.queue = [];
  }

  private send(payload: unknown): void {
    if (this.socket?.readyState === WebSocket.OPEN) {
      this.socket.send(JSON.stringify(payload));
    }
  }
}
