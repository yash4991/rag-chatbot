import { Injectable, signal } from '@angular/core';
import { Observable } from 'rxjs';

import { API_URL } from './api-url';
import {
  ApiConfig,
  ChatEvent,
  ConversationSummary,
  DemoUser,
  Provider,
  Session,
  StoredMessage,
} from './chat.models';

const SESSION_KEY = 'atlas.session';

/** Thrown when the API rejects the token (expired or signed with an old secret). */
export class SignedOutError extends Error {}

@Injectable({ providedIn: 'root' })
export class ChatService {
  /** The signed-in user and their token; kept in localStorage so a reload stays signed in. */
  readonly session = signal<Session | null>(loadSession());

  async getConfig(): Promise<ApiConfig> {
    const res = await fetch(`${API_URL}/config`);
    if (!res.ok) throw new Error(`GET /config failed: ${res.status}`);
    return res.json();
  }

  async getUsers(): Promise<DemoUser[]> {
    const res = await fetch(`${API_URL}/auth/users`);
    if (!res.ok) throw new Error(`GET /auth/users failed: ${res.status}`);
    return res.json();
  }

  async signIn(username: string): Promise<void> {
    const res = await fetch(`${API_URL}/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username }),
    });
    if (!res.ok) throw new Error(`POST /auth/login failed: ${res.status}`);
    const body = await res.json();
    const session: Session = { token: body.access_token, user: body.user };
    localStorage.setItem(SESSION_KEY, JSON.stringify(session));
    this.session.set(session);
  }

  signOut(): void {
    localStorage.removeItem(SESSION_KEY);
    this.session.set(null);
  }

  async listConversations(): Promise<ConversationSummary[]> {
    const res = await fetch(`${API_URL}/conversations`, { headers: this.headers() });
    this.checkAuth(res);
    if (!res.ok) throw new Error(`GET /conversations failed: ${res.status}`);
    return res.json();
  }

  async getConversation(id: string): Promise<StoredMessage[]> {
    const res = await fetch(`${API_URL}/conversations/${id}`, { headers: this.headers() });
    this.checkAuth(res);
    if (!res.ok) throw new Error(`GET /conversations/${id} failed: ${res.status}`);
    return (await res.json()).messages;
  }
  /** Thumbs up (true) or down (false) on an answer; recorded as a score on its trace. */
  async sendFeedback(traceId: string, up: boolean): Promise<void> {
    const res = await fetch(`${API_URL}/feedback`, {
      method: 'POST',
      headers: this.headers(),
      body: JSON.stringify({ trace_id: traceId, value: up ? 1 : 0 }),
    });
    this.checkAuth(res);
    if (!res.ok) throw new Error(`POST /feedback failed: ${res.status}`);
  }

  /**
   * POST /chat and emit each Server-Sent Event as it arrives.
   * EventSource only supports GET, so this reads the response body stream with fetch.
   * Unsubscribing aborts the request (the Stop button).
   * conversationId null starts a new conversation; the server returns its ID in `meta`.
   */
  streamChat(
    question: string,
    provider: Provider,
    conversationId: string | null,
  ): Observable<ChatEvent> {
    return new Observable<ChatEvent>((subscriber) => {
      const controller = new AbortController();

      (async () => {
        const res = await fetch(`${API_URL}/chat`, {
          method: 'POST',
          headers: this.headers(),
          body: JSON.stringify({ question, provider, conversation_id: conversationId }),
          signal: controller.signal,
        });
        this.checkAuth(res);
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

  private headers(): Record<string, string> {
    const token = this.session()?.token;
    return {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    };
  }

  private checkAuth(res: Response): void {
    if (res.status === 401) {
      this.signOut();
      throw new SignedOutError('Your session expired. Please sign in again.');
    }
  }
}

function loadSession(): Session | null {
  try {
    return JSON.parse(localStorage.getItem(SESSION_KEY) ?? 'null');
  } catch {
    return null;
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
