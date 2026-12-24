export type MessageRole = "user" | "assistant";

export type ToolStatus =
  | "running"
  | "success"
  | "error"
  | "interrupted";

export interface ToolCall {
  id: string;
  name: string;
  arguments?: Record<string, unknown>;
  status: ToolStatus;
  result?: unknown;
}

export interface TurnMetrics {
  tool_calls: number;
  input_tokens?: number;
  output_tokens?: number;
  usage_complete?: boolean;
  estimated_cost_usd?: number;
  latency_ms?: number;
}

export interface ChatMessage {
  id: string;
  role: MessageRole;
  content: string;
  tools: ToolCall[];
  metrics?: TurnMetrics;
}

export interface HistoryMessage {
  role: MessageRole;
  content: string;
}

export interface PendingApproval {
  kind: string;
  stage?: number | string;
  total?: number;
  amount?: number;
  cart_revision?: number;
}

export interface ChatHistory {
  messages: HistoryMessage[];
  pending: PendingApproval | null;
  last_order_id: string | null;
}

export interface DoneEvent {
  reply: string;
  pending: boolean;
  last_order_id: string | null;
  metrics?: TurnMetrics;
}

export interface ServerEvent {
  event: string;
  data: Record<string, unknown>;
}