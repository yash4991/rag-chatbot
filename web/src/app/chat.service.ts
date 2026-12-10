import { Injectable } from '@angular/core';
import { Observable } from 'rxjs';

import { API_URL } from './api-url';
import { ApiConfig, ChatEvent, Provider } from './chat.models';

@Injectable({ providedIn: 'root' })
export class ChatService {
  async getConfig(): Promise<ApiConfig> {
    const res = await fetch(`${API_URL}/config`);
    if (!res.ok) throw new Error(`GET /config failed: ${res.status}`);
    return res.json();
  }

  /**
   * POST /chat and emit each Server-Sent Event as it arrives.
   * EventSource only supports GET, so this reads the response body stream with fetch.
   * Unsubscribing aborts the request (the Stop button).
   * conversationId null starts a new conversation; the server returns its ID in meta.
   */
  streamChat(question: string, provider: Provider, conversationId: string | null): Observable<ChatEvent> {
    return new Observable<ChatEvent>((subscriber) => {
      const controller = new AbortController();

      (async () => {
        const res = await fetch(`${API_URL}/chat`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ question, provider, conversation_id: conversationId }),
          signal: controller.signal,
        });
        if (!res.ok || !res.body) throw new Error(`POST /chat failed: ${res.status}`);

        const reader = res.body.pipeThrough(new TextDecoderStream()).getReader();
        let buffer = '';
        while (true) {
          const { value, done } = await reader.read();
          if (done) break;
          buffer += value;
          // Events are separated by a blank line.
          let end: number;
          while ((end = buffer.indexOf('\n\n')) !== -1) {
            const event = parseEvent(buffer.slice(0, end));
            buffer = buffer.slice(end + 2);
            if (event) subscriber.next(event);
          }
        }
        subscriber.complete();
      })().catch((err) => {
        if (!controller.signal.aborted) subscriber.error(err);
      });

      return () => controller.abort();
    });
  }
}

function parseEvent(block: string): ChatEvent | null {
  let type = 'message';
  const data: string[] = [];
  for (const line of block.split('\n')) {
    if (line.startsWith('event: ')) type = line.slice(7);
    else if (line.startsWith('data: ')) data.push(line.slice(6));
  }
  if (!data.length) return null;
  return { type, ...JSON.parse(data.join('\n')) } as ChatEvent;
}
