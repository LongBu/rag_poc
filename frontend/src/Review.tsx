import {useEffect, useRef, useState, type FormEvent} from "react";
import {record, type Config} from "./data";

type Finding = {
  file: string; side: "old" | "new"; line: number | null; evidence: string;
  category: string; severity: string; explanation: string; suggestedFix: string; link?: string;
};
type Result = {
  status: "reviewed" | "no_changes"; repository: string; number: number;
  headSha: string; partial: boolean; reviewedHunks: number; findings: Finding[];
};

const repositoryPattern = /^[A-Za-z0-9-]+\/[A-Za-z0-9_.-]+$/;
const shaPattern = /^[0-9a-f]{40}$/;
const validUrl = (url: string) => /^https:\/\/github\.com\/[A-Za-z0-9][A-Za-z0-9-]{0,38}\/[A-Za-z0-9_.-]{1,100}\/pull\/[1-9][0-9]{0,9}\/?$/.test(url);

function isFinding(value: unknown): value is Finding {
  return record(value)
    && ["file", "evidence", "explanation", "suggestedFix"].every(key => typeof value[key] === "string" && Boolean(value[key]))
    && typeof value.category === "string" && ["bug", "security", "missing_test"].includes(value.category)
    && typeof value.severity === "string" && ["low", "medium", "high"].includes(value.severity)
    && (value.side === "old" || value.side === "new")
    && (value.line === null || (Number.isSafeInteger(value.line) && Number(value.line) > 0));
}

function evidenceLink(finding: Finding): string | undefined {
  if (typeof finding.link !== "string") return undefined;
  const prefix = /^https:\/\/github\.com\/[A-Za-z0-9-]+\/[A-Za-z0-9_.-]+\/blob\/[0-9a-f]{40}\//.exec(finding.link);
  if (!prefix || finding.link.includes("\\")) return undefined;
  const path = finding.file.split("/").map(part => encodeURIComponent(part).replace(/[!'()*]/g, character => "%" + character.charCodeAt(0).toString(16).toUpperCase())).join("/");
  const suffix = finding.line === null ? path : `${path}#L${finding.line}`;
  if (finding.link !== prefix[0] + suffix || finding.file.split("/").some(part => ["", ".", ".."].includes(part))) return undefined;
  return finding.link;
}

async function fetchReview(config: Config, token: string, url: string, signal: AbortSignal): Promise<Result> {
  const response = await fetch(`${config.apiUrl}/review`, {
    method: "POST", signal, headers: {"Content-Type": "application/json", Authorization: `Bearer ${token}`},
    body: JSON.stringify({url}),
  });
  if (!response.ok) {
    const body: unknown = await response.json().catch(() => null);
    throw new Error(record(body) && typeof body.error === "string" ? body.error : "Review failed. Check your sign-in or connection and retry.");
  }
  const data: unknown = await response.json();
  if (!record(data) || (data.status !== "reviewed" && data.status !== "no_changes")
      || typeof data.repository !== "string" || !repositoryPattern.test(data.repository)
      || !Number.isSafeInteger(data.number) || Number(data.number) <= 0
      || typeof data.headSha !== "string" || !shaPattern.test(data.headSha)
      || typeof data.partial !== "boolean" || !Number.isSafeInteger(data.reviewedHunks)
      || Number(data.reviewedHunks) < 0 || !Array.isArray(data.findings)
      || data.findings.length > 10 || !data.findings.every(isFinding)
      || (data.status === "no_changes" && (data.partial || data.findings.length > 0 || data.reviewedHunks !== 0))) {
    throw new Error("Invalid review response.");
  }
  return {status: data.status, repository: data.repository, number: Number(data.number),
    headSha: data.headSha, partial: data.partial, reviewedHunks: Number(data.reviewedHunks), findings: data.findings};
}

export function Review({config, token}: {config: Config; token: string}) {
  const [url, setUrl] = useState("");
  const [pending, setPending] = useState(false);
  const [notice, setNotice] = useState("");
  const [result, setResult] = useState<Result | null>(null);
  const current = useRef<AbortController | null>(null);
  useEffect(() => () => {current.current?.abort();}, []);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (current.current || !validUrl(url)) return;
    const attempt = new AbortController();
    current.current = attempt;
    setPending(true);
    setNotice("");
    setResult(null);
    try {
      const data = await fetchReview(config, token, url, attempt.signal);
      if (!attempt.signal.aborted) setResult(data);
    } catch (error) {
      if (!attempt.signal.aborted) setNotice(error instanceof Error ? error.message : "Review failed. Try again.");
    } finally {
      if (!attempt.signal.aborted) {
        current.current = null;
        setPending(false);
      }
    }
  }

  return <section aria-label="Pull request review">
    <form onSubmit={event => void submit(event)}>
      <label htmlFor="pr-url">GitHub pull request URL</label>
      <input id="pr-url" type="url" value={url} disabled={pending} onChange={event => setUrl(event.target.value)}/>
      <button type="submit" disabled={pending || !validUrl(url)}>Review pull request</button>
    </form>
    <p role="status">{pending ? "Reviewing pull request…" : notice}</p>
    {result && <section aria-label="Review result">
      <h2>{result.repository} #{result.number}</h2>
      <p>Reviewed commit <code>{result.headSha}</code></p>
      {result.status === "reviewed" && <p>Diff hunks reviewed: {result.reviewedHunks}</p>}
      {result.partial && <p>Partial review. Some changes or findings could not be verified.</p>}
      {result.status === "no_changes" ? <p>No changes to review.</p> :
        result.findings.length === 0 ? <p>No findings identified in the reviewed scope.</p> :
          <><h3>AI-generated findings</h3>{result.findings.map((finding, index) => {
            const link = evidenceLink(finding);
            const location = `${finding.file}${finding.line === null ? " (file-wide)" : `:${finding.line}`} (${finding.side === "old" ? "old" : "new"} side)`;
            return <article key={index}>
              <h4>{finding.severity} · {finding.category.replace("_", " ")}</h4>
              <p>{link ? <a href={link}>{location}</a> : location}</p>
              <pre>{finding.evidence}</pre>
              <p>{finding.explanation}</p><p>{finding.suggestedFix}</p>
            </article>;
          })}</>}
    </section>}
  </section>;
}
