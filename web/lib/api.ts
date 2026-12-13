// Talks to FastAPI. Every call carries the Clerk session token as a Bearer token; FastAPI
// verifies it and decides what the caller may do (src/research_assistant/auth.py, api.py).
// Nothing here decides access: hiding a button is only a hint, the API is the check.

export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000").replace(/\/+$/, "");

export type Me = {
  user_id: string;
  role: string;
  access_level: string;
  org_id: string | null;
  permissions: string[];
  via: string;
};

export type Workflow = { name: string; pattern: string; description: string };

export type Evidence = { id: string; title: string; url: string };

export type Report = {
  title: string;
  executive_summary: string;
  sections: { heading: string; body: string }[];
  limitations: string;
  follow_up_questions: string[];
  cited_ids: string[];
};

export type Metrics = {
  duration_s: number;
  cost_usd: number;
  requests: number;
  searches: number;
  failed_sources: number;
  refinements: number;
  input_tokens: number;
  output_tokens: number;
  access_denials?: string[];
};

export type Outcome = {
  status: string;
  message?: string | null;
  report?: Report | null;
  evidence: Evidence[];
  metrics: Metrics;
};

export type StreamEvent = { type: string; message?: string; outcome?: Outcome };

export class ApiError extends Error {
  constructor(
    public status: number,
    public detail: string,
  ) {
    super(`${status}: ${detail}`);
  }
}

type TokenSource = () => Promise<string | null>;

async function authHeaders(getToken: TokenSource): Promise<Record<string, string>> {
  const token = await getToken();
  return token ? { Authorization: `Bearer ${token}` } : {};
}

async function fail(res: Response): Promise<never> {
  const body = (await res.json().catch(() => ({}))) as { detail?: unknown };
  const detail = typeof body.detail === "string" ? body.detail : res.statusText;
  throw new ApiError(res.status, detail);
}

export async function getJson<T>(path: string, getToken: TokenSource): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, { headers: await authHeaders(getToken) });
  if (!res.ok) await fail(res);
  return (await res.json()) as T;
}

// EventSource cannot send an Authorization header, so the server-sent events are read
// from a fetch() body stream instead (ADR-0006).
export async function streamResearch(
  query: string,
  workflow: string,
  getToken: TokenSource,
  onEvent: (event: StreamEvent) => void,
): Promise<void> {
  const res = await fetch(`${API_URL}/api/research`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...(await authHeaders(getToken)) },
    body: JSON.stringify({ query, workflow }),
  });
  if (!res.ok) await fail(res);
  if (!res.body) throw new ApiError(502, "empty response");
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let cut: number;
    while ((cut = buffer.indexOf("\n\n")) >= 0) {
      const chunk = buffer.slice(0, cut);
      buffer = buffer.slice(cut + 2);
      const data = chunk.split("\n").find((line) => line.startsWith("data: "));
      if (data) onEvent(JSON.parse(data.slice(6)) as StreamEvent);
    }
  }
}
