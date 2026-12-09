import { Component, ElementRef, OnInit, computed, inject, signal, viewChild } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Subscription } from 'rxjs';

import { ApiConfig, ChatEvent, ChatMessage, Provider, Source } from './chat.models';
import { ChatService } from './chat.service';
import { MarkdownRenderer } from './markdown';

const EXAMPLES = [
  'How many days of annual leave do I get?',
  'What is the hotel limit per night in London?',
  'What does error QF-PAY-2009 mean?',
  'How many days a week do I need to be in the office?',
];

@Component({
  selector: 'app-root',
  imports: [FormsModule],
  templateUrl: './app.html',
  styleUrl: './app.css',
})
export class App implements OnInit {
  private readonly chat = inject(ChatService);
  protected readonly md = inject(MarkdownRenderer);
  private readonly thread = viewChild<ElementRef<HTMLElement>>('thread');

  protected readonly examples = EXAMPLES;
  protected readonly config = signal<ApiConfig | null>(null);
  protected readonly configError = signal<string | null>(null);
  protected readonly provider = signal<Provider>('ollama');
  protected readonly messages = signal<ChatMessage[]>([]);
  protected readonly selected = signal<Source | null>(null);
  protected readonly draft = signal('');
  protected readonly busy = computed(() => {
    const last = this.messages().at(-1);
    return last?.status === 'retrieving' || last?.status === 'streaming';
  });

  private subscription?: Subscription;

  async ngOnInit(): Promise<void> {
    try {
      const config = await this.chat.getConfig();
      this.config.set(config);
      this.provider.set(config.default_provider);
    } catch {
      this.configError.set('Cannot reach the Atlas API at port 8000. Is it running?');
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
      { role: 'assistant', text: '', status: 'retrieving' },
    ]);
    this.scrollToBottom();

    this.subscription = this.chat.streamChat(question, this.provider()).subscribe({
      next: (event) => this.apply(event),
      error: () =>
        this.patchLast({ status: 'error', error: 'Could not reach the Atlas API. Please retry.' }),
      complete: () => {
        if (this.busy()) this.patchLast({ status: 'done' });
      },
    });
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

  protected seconds(ms: number | null | undefined): string {
    return ms == null ? '–' : `${(ms / 1000).toFixed(1)} s`;
  }

  private apply(event: ChatEvent): void {
    switch (event.type) {
      case 'meta':
        this.patchLast({ traceUrl: event.trace_url });
        break;
      case 'citations':
        this.patchLast({ sources: event.sources, status: 'streaming' });
        break;
      case 'token':
        this.messages.update((m) => {
          const last = m.at(-1)!;
          return [...m.slice(0, -1), { ...last, text: last.text + event.text }];
        });
        this.scrollToBottom();
        break;
      case 'done':
        this.patchLast({
          status: 'done',
          cited: event.cited,
          model: event.model,
          latencyMs: event.latency_ms,
          firstTokenMs: event.first_token_ms,
        });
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
