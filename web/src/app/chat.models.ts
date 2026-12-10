export type Provider = 'gemini' | 'ollama';

export interface Source {
  id: string; // "S1"
  chunk_id: string;
  doc_id: string;
  title: string;
  section: string;
  text: string;
  score: number;
  source_type: 'policy_pdf' | 'handbook_md';
  path: string;
  updated_at: string;
  acl_groups: string[];
}

export interface ProviderInfo {
  available: boolean;
  model: string;
}

export interface ApiConfig {
  providers: Record<Provider, ProviderInfo>;
  default_provider: Provider;
}

/** Server-Sent Events from POST /chat. */
export type ChatEvent =
  | { type: 'meta'; trace_id: string; trace_url: string | null; provider: Provider }
  | { type: 'citations'; sources: Source[] }
  | { type: 'token'; text: string }
  | { type: 'done'; cited: string[]; model: string | null; latency_ms: number; first_token_ms: number | null }
  | { type: 'error'; message: string };

export interface ChatMessage {
  role: 'user' | 'assistant';
  text: string;
  status?: 'retrieving' | 'streaming' | 'done' | 'stopped' | 'error';
  sources?: Source[];
  cited?: string[];
  model?: string | null;
  traceUrl?: string | null;
  latencyMs?: number;
  firstTokenMs?: number | null;
  error?: string;
}
