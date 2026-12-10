export type Provider = 'gemini' | 'ollama';

export interface Source {
  id: string; // "S1"
  chunk_id: string;
  doc_id: string;
  title: string;
  section: string;
  text: string;
  score: number; // RRF score, or the rerank score when reranking is on (higher = better)
  search_rank: number; // position from hybrid search, before reranking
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

export interface RetrievedChunk {
  doc_id: string;
  section: string;
  score: number;
  search_rank: number;
  kept: boolean;
}

/** One agent step, for the debug panel. Fields depend on the step. */
export interface AgentStep {
  step: 'condense' | 'retrieve' | 'grade' | 'rewrite' | 'generate' | 'verify' | 'abstain';
  ms: number;
  standalone?: string; // condense
  query?: string; // retrieve, rewrite
  reranked?: boolean; // retrieve
  threshold?: number | null; // retrieve, only when reranked
  chunks?: RetrievedChunk[]; // retrieve
  relevant?: boolean; // grade
  verdict?: string; // grade
  model?: string | null; // generate
  passed?: boolean; // verify
  reason?: string | null; // grade, verify, abstain
}

/** Server-Sent Events from POST /chat. */
export type ChatEvent =
  | {
      type: 'meta';
      trace_id: string;
      trace_url: string | null;
      provider: Provider;
      conversation_id: string;
    }
  | ({ type: 'step' } & AgentStep)
  | { type: 'citations'; sources: Source[] }
  | { type: 'token'; text: string }
  | {
      type: 'done';
      answer: string;
      cited: string[];
      model: string | null;
      standalone: string | null;
      rejected: string | null;
      latency_ms: number;
      first_token_ms: number | null;
    }
  | { type: 'error'; message: string };

export interface ChatMessage {
  role: 'user' | 'assistant';
  text: string;
  status?: 'working' | 'streaming' | 'done' | 'stopped' | 'error';
  activity?: string; // what the agent is doing now, shown while working
  sources?: Source[];
  cited?: string[];
  steps?: AgentStep[];
  standalone?: string | null;
  rejected?: string | null;
  model?: string | null;
  traceUrl?: string | null;
  latencyMs?: number;
  firstTokenMs?: number | null;
  error?: string;
}
