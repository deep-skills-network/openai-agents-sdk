"use client";

import { Show, SignInButton, UserButton, useAuth } from "@clerk/react";
import { type FormEvent, Suspense, useCallback, useEffect, useState } from "react";
import {
  API_URL,
  ApiError,
  type Me,
  type Outcome,
  type Workflow,
  getJson,
  streamResearch,
} from "@/lib/api";

type Line = { text: string; tone?: "warning" | "error" | "good" };

export default function Home() {
  return (
    <main>
      <header>
        <h1>Engineering Research Assistant</h1>
        <Suspense>
          <div className="who">
            <Show when="signed-out">
              <SignInButton mode="modal">
                <button type="button">Sign in</button>
              </SignInButton>
            </Show>
            <Show when="signed-in">
              <UserButton />
            </Show>
          </div>
        </Suspense>
      </header>
      <Suspense>
        <Show when="signed-out">
          <p>
            Sign in to run research. What you may do depends on your role, which the API reads from
            your Clerk session token and checks against <code>policy/rbac.yaml</code>.
          </p>
        </Show>
        <Show when="signed-in">
          <Workspace />
        </Show>
      </Suspense>
      <footer>
        Reports are generated from public sources and may be wrong. Check the cited sources before
        acting on them. API: <code>{API_URL}</code>
      </footer>
    </main>
  );
}

function Workspace() {
  const { getToken } = useAuth();
  const token = useCallback(() => getToken(), [getToken]);
  const [me, setMe] = useState<Me | null>(null);
  const [meError, setMeError] = useState<string | null>(null);
  const [workflows, setWorkflows] = useState<Workflow[]>([]);
  const [workflow, setWorkflow] = useState("evaluator");
  const [query, setQuery] = useState("");
  const [busy, setBusy] = useState(false);
  const [log, setLog] = useState<Line[]>([]);
  const [outcome, setOutcome] = useState<Outcome | null>(null);

  useEffect(() => {
    getJson<Me>("/api/me", token).then(setMe, (err: unknown) => setMeError(describe(err)));
    getJson<Workflow[]>("/api/workflows", token).then(setWorkflows, () => setWorkflows([]));
  }, [token]);

  const add = (line: Line) => setLog((lines) => [...lines, line]);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setLog([]);
    setOutcome(null);
    try {
      await streamResearch(query, workflow, token, (ev) => {
        if (ev.type === "result" && ev.outcome) {
          const o = ev.outcome;
          add({ text: `Finished: ${o.status}${o.message ? `: ${o.message}` : ""}`, tone: o.status === "succeeded" ? "good" : "warning" });
          for (const denial of o.metrics.access_denials ?? []) add({ text: `Not allowed for your role: ${denial}`, tone: "warning" });
          setOutcome(o);
        } else if (ev.message) {
          add({ text: ev.message, tone: ev.type === "warning" ? "warning" : ev.type === "error" ? "error" : undefined });
        }
      });
    } catch (err) {
      add({ text: describe(err), tone: "error" });
    } finally {
      setBusy(false);
    }
  }

  const canResearch = me?.permissions.includes("research:run") ?? false;
  const chosen = workflows.find((w) => w.name === workflow);

  return (
    <>
      <section className="panel">
        {meError ? (
          <p className="error">The API refused your sign-in: {meError}</p>
        ) : me ? (
          <>
            <div className="who">
              signed in as <span className="role">{me.role}</span> access level{" "}
              <span className="role">{me.access_level}</span>
            </div>
            <div className="perms">
              {me.permissions.map((p) => (
                <span key={p}>{p}</span>
              ))}
            </div>
          </>
        ) : (
          <p className="hint">Checking your role with the API…</p>
        )}
      </section>

      <form onSubmit={onSubmit} style={{ marginTop: 20 }}>
        <div>
          <label htmlFor="query">Research question</label>
          <textarea
            id="query"
            required
            minLength={8}
            maxLength={500}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="e.g. Compare open-source agent frameworks for enterprise use"
          />
        </div>
        <div className="row">
          <div>
            <label htmlFor="workflow">Workflow pattern</label>
            <select id="workflow" value={workflow} onChange={(e) => setWorkflow(e.target.value)}>
              {workflows.map((w) => (
                <option key={w.name} value={w.name}>
                  {w.name}: {w.pattern}
                </option>
              ))}
            </select>
          </div>
          <button type="submit" disabled={busy}>
            {busy ? "Researching…" : "Research"}
          </button>
        </div>
        <div className="hint">{chosen?.description}</div>
        {me && !canResearch && (
          <div className="warning">
            Your role ({me.role}) does not have research:run. The button still works so you can see
            the API refuse it: the screen only hints, the API decides.
          </div>
        )}
      </form>

      {log.length > 0 && (
        <section className="panel log">
          {log.map((line, i) => (
            <div key={i} className={line.tone}>
              {line.text}
            </div>
          ))}
        </section>
      )}

      {outcome && <Result outcome={outcome} />}
    </>
  );
}

function Result({ outcome }: { outcome: Outcome }) {
  const m = outcome.metrics;
  const items: [string, string | number][] = [
    ["status", outcome.status],
    ["duration", `${m.duration_s} s`],
    ["cost", `$${m.cost_usd.toFixed(4)}`],
    ["model calls", m.requests],
    ["searches", m.searches],
    ["failed sources", m.failed_sources],
    ["refinements", m.refinements],
    ["tokens in/out", `${m.input_tokens}/${m.output_tokens}`],
  ];
  const report = outcome.report;
  const cited = new Set(report?.cited_ids ?? []);
  const sources = outcome.evidence.filter((e) => cited.has(e.id));
  return (
    <>
      <section className="panel metrics">
        {items.map(([k, v]) => (
          <div className="metric" key={k}>
            <b>{v}</b>
            <span>{k}</span>
          </div>
        ))}
      </section>
      {report && (
        // The report comes from untrusted web content: React escapes all text, and only
        // http(s) source links are rendered. No HTML from the report is ever injected.
        <article className="panel report">
          <h2 style={{ fontSize: "1.4rem", marginTop: 0 }}>{report.title}</h2>
          <p>{report.executive_summary}</p>
          {report.sections.map((s) => (
            <section key={s.heading}>
              <h2>{s.heading}</h2>
              {s.body.split("\n").filter(Boolean).map((para, i) => (
                <p key={i}>{para}</p>
              ))}
            </section>
          ))}
          <h2>Limitations</h2>
          <p>{report.limitations}</p>
          {report.follow_up_questions.length > 0 && (
            <>
              <h2>Follow-up questions</h2>
              <ul>
                {report.follow_up_questions.map((q) => (
                  <li key={q}>{q}</li>
                ))}
              </ul>
            </>
          )}
          {sources.length > 0 && (
            <>
              <h2>Sources</h2>
              <ul>
                {sources.map((e) => (
                  <li key={e.id}>
                    [{e.id}]{" "}
                    {/^https?:\/\//.test(e.url) ? (
                      <a href={e.url} target="_blank" rel="noopener noreferrer">
                        {e.title}
                      </a>
                    ) : (
                      e.title
                    )}
                  </li>
                ))}
              </ul>
            </>
          )}
        </article>
      )}
    </>
  );
}

function describe(err: unknown): string {
  if (err instanceof ApiError) {
    if (err.status === 401) return `401 not signed in or token rejected (${err.detail})`;
    if (err.status === 403) return `403 not allowed for your role (${err.detail})`;
    return `Error ${err.status}: ${err.detail}`;
  }
  return `Cannot reach the API at ${API_URL}. Is it running, and is this page's origin in RA_CLERK_AUTHORIZED_PARTIES? (${String(err)})`;
}
