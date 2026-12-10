import { Component, ElementRef, OnInit, computed, inject, signal, viewChild } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Subscription } from 'rxjs';

import {
  AgentStep,
  ApiConfig,
  ChatEvent,
  ChatMessage,
  ConversationSummary,
  DemoUser,
  StoredMessage,
  Provider,
  Source,
} from './chat.models';
import { ChatService, SignedOutError } from './chat.service';
import { MarkdownRenderer } from './markdown';

const EXAMPLES = [
  'How many days of annual leave do I get?',
  'What is the hotel limit per night in London?',
  'What does error QF-PAY-2009 mean?',
  'How many days a week do I need to be in the office?',
];

/** What the agent does next, given the step that just finished (shown while it works). */
function nextActivity(step: AgentStep): string {
  switch (step.step) {
    case 'check_input':
      return step.blocked ? 'Refusing the request…' : 'Searching documents…';
    case 'condense':
      return 'Searching documents…';
    case 'retrieve':
      return 'Checking the sources…';
    case 'grade':
      return step.relevant ? 'Writing answer…' : 'Searching again with a better query…';
    case 'rewrite':
      return 'Searching again with a better query…';
    default:
      return 'Checking citations…';
  }
}

@Component({
  selector: 'app-root',
  imports: [FormsModule],
  templateUrl: './app.html',
  styleUrl: './app.css',
})
export class App implements OnInit {
  private readonly chat = inject(ChatService);
  protected readonly session = this.chat.session;
  protected readonly users = signal<DemoUser[]>([]);
  protected readonly conversations = signal<ConversationSummary[]>([]);
  protected readonly md = inject(MarkdownRenderer);
  private readonly thread = viewChild<ElementRef<HTMLElement>>('thread');

  protected readonly examples = EXAMPLES;
  protected readonly config = signal<ApiConfig | null>(null);
  protected readonly configError = signal<string | null>(null);
  protected readonly provider = signal<Provider>('ollama');
  protected readonly messages = signal<ChatMessage[]>([]);
  protected readonly selected = signal<Source | null>(null);
  protected readonly draft = signal('');
  /** Set by the server on the first answer; sent back so follow-ups have context. */
  protected readonly conversationId = signal<string | null>(null);
  protected readonly busy = computed(() => {
    const last = this.messages().at(-1);
    return last?.status === 'working' || last?.status === 'streaming';
  });

  private subscription?: Subscription;

  async ngOnInit(): Promise<void> {
    try {
      const config = await this.chat.getConfig();
      this.config.set(config);
      this.provider.set(config.default_provider);
      this.users.set(await this.chat.getUsers());
      if (this.session()) await this.refreshConversations();
    } catch {
      this.configError.set('Cannot reach the Atlas API at port 8000. Is it running?');
    }
  }

  /** Reload the sidebar list (after sign-in and after each answer, which may start a chat). */
  protected async refreshConversations(): Promise<void> {
    try {
      this.conversations.set(await this.chat.listConversations());
    } catch {
      // The list is a convenience: chatting still works without it.
    }
  }

  /** Open a past conversation: its messages, sources and debug steps, as they were saved. */
  protected async openConversation(id: string): Promise<void> {
    if (this.busy() || id === this.conversationId()) return;
    try {
      const stored = await this.chat.getConversation(id);
      this.selected.set(null);
      this.conversationId.set(id);
      this.messages.set(stored.map(toChatMessage));
      this.scrollToBottom();
    } catch {
      await this.refreshConversations(); // it may be gone; show the current list
    }
  }

  protected send(question = this.draft()): void {
    question = question.trim();
    if (!question || this.busy()) return;
    this.draft.set('');
    this.selected.set(null);
    this.messages.update((m) => [
      ...m,
      { role: 'user', text: question },
      { role: 'assistant', text: '', status: 'working', activity: 'Understanding the question…', steps: [] },
    ]);
    this.scrollToBottom();

    this.subscription = this.chat
      .streamChat(question, this.provider(), this.conversationId())
      .subscribe({
      next: (event) => this.apply(event),
      error: (err) =>
        this.patchLast({
          status: 'error',
          error:
            err instanceof SignedOutError
              ? err.message
              : 'Could not reach the Atlas API. Please retry.',
        }),
      complete: () => {
        if (this.busy()) this.patchLast({ status: 'done' });
        // The server saves the answer before closing the stream, so the list is current now.
        this.refreshConversations();
      },
    });
  }

  protected async signIn(username: string): Promise<void> {
    await this.chat.signIn(username);
    this.newChat();
    await this.refreshConversations();
  }

  /** Signing out also clears the chat: the next user must not see the last one's answers. */
  protected signOut(): void {
    this.newChat();
    this.conversations.set([]);
    this.chat.signOut();
  }

  protected async rate(message: ChatMessage, up: boolean): Promise<void> {
    if (!message.traceId) return;
    const feedback = up ? 'up' : 'down';
    this.messages.update((m) => m.map((x) => (x === message ? { ...x, feedback } : x)));
    try {
      await this.chat.sendFeedback(message.traceId, up);
    } catch {
      this.messages.update((m) =>
        m.map((x) => (x.traceId === message.traceId ? { ...x, feedback: undefined } : x)),
      );
    }
  }

  /** Forget the conversation: the next question starts fresh, without history. */
  protected newChat(): void {
    if (this.busy()) this.stop();
    this.messages.set([]);
    this.selected.set(null);
    this.conversationId.set(null);
  }

  protected stop(): void {
    this.subscription?.unsubscribe();
    this.patchLast({ status: 'stopped' });
  }

  protected onKeydown(event: KeyboardEvent): void {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault();
      this.send();
    }
  }

  /** Citation chips are plain HTML inside the rendered answer, so clicks are delegated here. */
  protected onAnswerClick(event: MouseEvent, message: ChatMessage): void {
    const chip = (event.target as HTMLElement).closest<HTMLElement>('button.cite');
    if (chip) this.openSource(message, chip.dataset['source'] ?? '');
  }

  protected openSource(message: ChatMessage, id: string): void {
    this.selected.set(message.sources?.find((s) => s.id === id) ?? null);
  }

  protected sourceIds(message: ChatMessage): string[] {
    return message.sources?.map((s) => s.id) ?? [];
  }

  protected isCited(message: ChatMessage, id: string): boolean {
    return message.cited?.includes(id) ?? false;
  }

  /** "14:05" today, "3 Dec" otherwise. */
  protected when(iso: string): string {
    const d = new Date(iso);
    const today = d.toDateString() === new Date().toDateString();
    return today
      ? d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
      : d.toLocaleDateString([], { day: 'numeric', month: 'short' });
  }

  protected seconds(ms: number | null | undefined): string {
    return ms == null ? '–' : `${(ms / 1000).toFixed(1)} s`;
  }

  private apply(event: ChatEvent): void {
    switch (event.type) {
      case 'meta':
        this.conversationId.set(event.conversation_id);
        this.patchLast({ traceUrl: event.trace_url, traceId: event.trace_id });
        break;
      case 'step': {
        const { type: _, ...step } = event;
        this.messages.update((m) => {
          const last = m.at(-1)!;
          return [
            ...m.slice(0, -1),
            { ...last, steps: [...(last.steps ?? []), step], activity: nextActivity(step) },
          ];
        });
        break;
      }
      case 'citations':
        // Replaced if the agent searches again with a rewritten query.
        this.patchLast({ sources: event.sources });
        break;
      case 'token':
        this.messages.update((m) => {
          const last = m.at(-1)!;
          return [
            ...m.slice(0, -1),
            { ...last, status: 'streaming', text: last.text + event.text },
          ];
        });
        this.scrollToBottom();
        break;
      case 'done':
        // The final answer replaces the streamed text: they differ when the citation check
        // rejected the answer, personal data was masked, the agent abstained without writing
        // one, or the input check refused the question.
        this.patchLast({
          status: 'done',
          text: event.answer,
          cited: event.cited,
          model: event.model,
          standalone: event.standalone,
          rejected: event.rejected,
          blocked: event.blocked,
          latencyMs: event.latency_ms,
          firstTokenMs: event.first_token_ms,
        });
        this.scrollToBottom();
        break;
      case 'error':
        this.patchLast({ status: 'error', error: event.message });
        break;
    }
  }

  private patchLast(patch: Partial<ChatMessage>): void {
    this.messages.update((m) => [...m.slice(0, -1), { ...m.at(-1)!, ...patch }]);
  }

  private scrollToBottom(): void {
    queueMicrotask(() => {
      const el = this.thread()?.nativeElement;
      if (el) el.scrollTop = el.scrollHeight;
    });
  }
}

/** A saved message, shaped like one that was just streamed. */
function toChatMessage(m: StoredMessage): ChatMessage {
  if (m.role === 'user') return { role: 'user', text: m.content };
  const d = m.details;
  return {
    role: 'assistant',
    text: m.content,
    status: 'done',
    traceId: m.trace_id ?? undefined,
    // Answers saved before details were stored come back as plain text.
    sourcesSaved: d != null,
    sources: d?.sources ?? [],
    cited: d?.cited ?? [],
    steps: d?.steps ?? [],
    model: d?.model ?? null,
    standalone: d?.standalone ?? null,
    rejected: d?.rejected ?? null,
    blocked: d?.blocked ?? false,
    latencyMs: d?.latency_ms,
    firstTokenMs: d?.first_token_ms ?? null,
  };
}
