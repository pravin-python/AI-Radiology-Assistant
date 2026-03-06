/**
 * API client for the AI Radiology Assistant backend.
 * Supports both SSE streaming and standard JSON responses.
 */

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api";

export interface Citation {
  title: string;
  authors: string[];
  journal: string;
  year: number | null;
  doi: string;
  pmid: string;
  url: string;
  abstract: string;
  verified: boolean;
}

export interface Source {
  id: string;
  source_type: string;
  title: string;
  content: string;
  url: string;
  score: number;
}

export interface ChatResponse {
  conversation_id: string;
  answer: string;
  citations: Citation[];
  sources: Source[];
  model_used: string;
  latency_ms: number;
}

export interface StreamEvent {
  event: "token" | "sources" | "citations" | "done" | "error";
  data: string;
}

export async function sendChatMessage(
  query: string,
  conversationId: string,
  onToken: (token: string) => void,
  onSources: (sources: Source[]) => void,
  onCitations: (citations: Citation[]) => void,
  onDone: () => void,
  onError: (error: string) => void
): Promise<void> {
  try {
    const response = await fetch(`${API_BASE}/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        query,
        conversation_id: conversationId,
        stream: true,
      }),
    });

    if (!response.ok) {
      throw new Error(`HTTP ${response.status}: ${response.statusText}`);
    }

    const reader = response.body?.getReader();
    if (!reader) throw new Error("No response body");

    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split("\n\n");
      buffer = lines.pop() || "";

      for (const line of lines) {
        if (!line.startsWith("data: ")) continue;
        try {
          const event: StreamEvent = JSON.parse(line.slice(6));
          switch (event.event) {
            case "token":
              onToken(event.data);
              break;
            case "sources":
              onSources(JSON.parse(event.data));
              break;
            case "citations":
              onCitations(JSON.parse(event.data));
              break;
            case "done":
              onDone();
              return;
            case "error":
              onError(event.data);
              return;
          }
        } catch {
          // Skip malformed events
        }
      }
    }
    onDone();
  } catch (error) {
    onError(error instanceof Error ? error.message : "Unknown error");
  }
}

export async function checkHealth(): Promise<{
  status: string;
  qdrant_connected: boolean;
  llm_provider: string;
}> {
  const res = await fetch(`${API_BASE}/health`);
  return res.json();
}
