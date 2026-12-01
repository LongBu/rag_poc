export type Config = {apiUrl: string; issuer: string; tenantId: string; spaClientId: string; apiAudience: string; apiScope: string; ownerObjectId: string};
export type Source = {id: string; citation: number; title: string; url: string; location: string; excerpt?: string};
export type Exchange = {user: string; assistant: string; timestamp: number; sources?: Source[]};
export type Usage = {input_tokens: number; output_tokens: number; embedding_tokens: number};
export type Answer = {text: string; usage: Usage; sources: Source[]};
export const record = (value: unknown): value is Record<string, unknown> => typeof value === "object" && value !== null && !Array.isArray(value);
export const count = (value: string) => Array.from(value).length;
export const validPrompt = (value: string) => value.trim().length > 0 && value.isWellFormed() && count(value) <= 4000;
export const bytes = (value: string) => new TextEncoder().encode(value).length;

const uuid = (value: unknown): value is string => typeof value === "string" && /^[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}$/.test(value);

export async function loadConfig(): Promise<Config> {
  const response = await fetch("/config.json", {cache: "no-store"});
  if (!response.ok) throw new Error("Configuration unavailable");
  const data: unknown = await response.json();
  if (!record(data)
      || !uuid(data.tenantId) || !uuid(data.spaClientId) || !uuid(data.apiAudience) || !uuid(data.ownerObjectId)
      || data.spaClientId.toLowerCase() === data.apiAudience.toLowerCase()
      || typeof data.issuer !== "string" || data.issuer !== `https://login.microsoftonline.com/${data.tenantId.toLowerCase()}/v2.0`
      || typeof data.apiScope !== "string" || data.apiScope !== `api://${data.apiAudience.toLowerCase()}/query`
      || typeof data.apiUrl !== "string" || location.protocol !== "https:" || data.apiUrl !== location.origin) {
    throw new Error("Invalid configuration");
  }
  return {
    apiUrl: data.apiUrl, issuer: data.issuer, tenantId: data.tenantId.toLowerCase(),
    spaClientId: data.spaClientId.toLowerCase(), apiAudience: data.apiAudience.toLowerCase(),
    apiScope: data.apiScope, ownerObjectId: data.ownerObjectId.toLowerCase(),
  };
}

export function validSources(value: unknown, legacy = false): value is Source[] {
  if (!Array.isArray(value) || value.length > 4) return false;
  const citations = new Set<number>();
  return value.every(source => {
    if (!record(source) || typeof source.id !== "string" || !/^[a-z][a-z0-9-]{0,63}$/.test(source.id)
        || !Number.isInteger(source.citation) || (source.citation as number) < 1 || (source.citation as number) > 4
        || citations.has(source.citation as number)
        || typeof source.title !== "string" || !source.title.trim() || count(source.title) > 500
        || typeof source.location !== "string" || !source.location.trim() || count(source.location) > 2000
        || typeof source.url !== "string"
        || !(source.url === `/sources/${source.id}` || /^https:\/\/learn\.microsoft\.com\/en-us\/azure\/[a-z0-9/-]+$/.test(source.url))
        || !(legacy && source.excerpt === undefined || typeof source.excerpt === "string" && source.excerpt.trim().length > 0 && source.excerpt.isWellFormed() && count(source.excerpt) <= 400)) return false;
    citations.add(source.citation as number);
    return true;
  });
}

export async function query(config: Config, token: string, prompt: string): Promise<Answer> {
  const response = await fetch(`${config.apiUrl}/query`, {method: "POST", headers: {"Content-Type": "application/json", Authorization: `Bearer ${token}`}, body: JSON.stringify({prompt})});
  if (!response.ok) throw new Error(response.status === 401 || response.status === 403 ? "Sign in again to continue." : "The request failed. Check your connection, access, or quota and retry deliberately.");
  const data: unknown = await response.json();
  if (!record(data) || typeof data.text !== "string" || !data.text.trim() || !record(data.usage)
      || !Number.isSafeInteger(data.usage.input_tokens) || (data.usage.input_tokens as number) < 0
      || !Number.isSafeInteger(data.usage.output_tokens) || (data.usage.output_tokens as number) < 0
      || !Number.isSafeInteger(data.usage.embedding_tokens) || (data.usage.embedding_tokens as number) < 0
      || !validSources(data.sources)) throw new Error("Invalid model response");
  return {text: data.text, usage: {input_tokens: data.usage.input_tokens as number, output_tokens: data.usage.output_tokens as number, embedding_tokens: data.usage.embedding_tokens as number},
    sources: data.sources.map(({id, citation, title, url, location, excerpt}) => ({id, citation, title, url, location, excerpt}))};
}
