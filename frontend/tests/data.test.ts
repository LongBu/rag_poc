import {bytes, count, loadConfig, query, record, validPrompt} from "../src/data";
import {config, pair} from "./fixtures";

beforeEach(() => {global.fetch = jest.fn();});
const fetchMock = () => jest.mocked(fetch);
function reply(data: unknown, status=200) {fetchMock().mockResolvedValue({ok: status<400, status, json: async () => data} as Response);}
test("Unicode counts and prompt validation", () => {
  expect(record({})).toBe(true);
  for (const value of [null, [], 1, ""]) expect(record(value)).toBe(false);
  expect(count("😀é")).toBe(2);
  expect(bytes("😀")).toBe(4);
  for (const value of ["", " ", "\ud800", "a".repeat(4001)]) expect(validPrompt(value)).toBe(false);
  expect(validPrompt("😀".repeat(4000))).toBe(true);
});
test("config loading", async () => {
  reply(config); expect(await loadConfig()).toEqual(config);
  expect(fetch).toHaveBeenCalledWith("/config.json", {cache: "no-store"});
  reply({}, 500); await expect(loadConfig()).rejects.toThrow("Configuration unavailable");
});
test.each([
  null, [],
  ...Object.keys(config).flatMap(key => [
    Object.fromEntries(Object.entries(config).filter(([field]) => field !== key)),
    {...config, [key]: null}, {...config, [key]: ""}, {...config, [key]: "invalid!"},
  ]),
  ...["tenantId", "spaClientId", "apiAudience", "ownerObjectId"].map(key => ({...config, [key]: "------------------------------------"})),
  {...config, spaClientId: config.apiAudience},
  {...config, issuer: "https://login.microsoftonline.com/common/v2.0"},
  {...config, issuer: "https://login.microsoftonline.com/organizations/v2.0"},
  {...config, issuer: `https://login.microsoftonline.com/${config.spaClientId}/v2.0`},
  {...config, issuer: config.issuer.replace("login.microsoftonline.com", "login.microsoftonline.com.evil.example")},
  {...config, issuer: config.issuer.replace("https:", "http:")},
  {...config, issuer: config.issuer + "/"},
  {...config, apiAudience: `api://${config.apiAudience}`},
  {...config, apiScope: `api://${config.spaClientId}/query`},
  {...config, apiScope: config.apiScope + " offline_access"},
  {...config, apiScope: config.apiScope.replace("/query", "/other")},
  {...config, apiUrl: "https://other.example"},
  {...config, apiUrl: "//localhost"},
  {...config, apiUrl: "http://localhost"},
  {...config, apiUrl: config.apiUrl + "/query"},
  {...config, apiUrl: config.apiUrl + "/"},
  {...config, apiUrl: "https://user:password@localhost"},
  {...config, apiUrl: "https://abc.execute-api.us-east-1.amazonaws.com"},
  {apiUrl: "https://abc.execute-api.us-east-1.amazonaws.com", issuer: "https://cognito-idp.us-east-1.amazonaws.com/us-east-1_test", clientId: "client", loginOrigin: "https://chat.auth.us-east-1.amazoncognito.com", ownerSub: config.ownerObjectId},
])("invalid config %#", async value => {
  reply(value); await expect(loadConfig()).rejects.toThrow("Invalid configuration");
});
test("public config strips extra fields and normalizes UUIDs", async () => {
  const tenant = "abcdefab-cdef-abcd-efab-cdefabcdefab";
  const api = "abcdefab-cdef-abcd-efab-cdefabcdefac";
  const expected = {...config, tenantId: tenant, apiAudience: api,
    issuer: `https://login.microsoftonline.com/${tenant}/v2.0`, apiScope: `api://${api}/query`};
  reply({...expected, tenantId: tenant.toUpperCase(), apiAudience: api.toUpperCase(),
    client_secret: "private-secret", password: "private-secret", apiKey: "private-secret"});
  const loaded = await loadConfig();
  expect(loaded).toEqual(expected);
  expect(JSON.stringify(loaded)).not.toContain("private-secret");
  expect(Object.keys(loaded).sort()).toEqual(Object.keys(config).sort());
  reply({...expected, spaClientId: api.toUpperCase()});
  await expect(loadConfig()).rejects.toThrow("Invalid configuration");
});
test("query payload and token usage", async () => {
  const answer = {text: "answer", sources: [], usage: {input_tokens: 10, output_tokens: 2, embedding_tokens: 3}};
  reply(answer); expect(await query(config, "token", "hi")).toEqual(answer);
  expect(fetch).toHaveBeenCalledWith(`${config.apiUrl}/query`, {method: "POST", headers: {"Content-Type": "application/json", Authorization: "Bearer token"}, body: JSON.stringify({prompt: "hi"})});
});
test.each([400, 401, 403, 429, 500])("safe query status %i", async status => {
  reply({error: "private"}, status);
  await expect(query(config, "token", "hi")).rejects.toThrow(status===401 || status===403 ? "Sign in again" : "request failed");
});
test.each([null, {text: 1}, {text: " "}, {text: "ok", usage: null},
  ...["input_tokens", "output_tokens"].flatMap(key => [null, -1, 1.5].map(value => ({text: "ok", usage: {input_tokens: 1, output_tokens: 1, [key]: value}})))])("invalid API data %#", async value => {
  reply(value); await expect(query(config, "token", "hi")).rejects.toThrow("Invalid model response");
});

const source = {id: "app-auth", citation: 1, title: "Authentication", location: "Identity", url: "/sources/app-auth", excerpt: "Supporting evidence"};
test("validated source metadata and separate embedding usage", async () => {
  const answer = {text: "Supported [1]", usage: {input_tokens: 2, output_tokens: 1, embedding_tokens: 3}, sources: [source]};
  reply({...answer, sources: [{...source, password: "synthetic-secret"}]});
  expect(await query(config,"token","question")).toEqual(answer);
  expect(JSON.stringify(fetchMock().mock.calls[0][1]?.body)).not.toContain("history");
});
test.each([null, {}, Array(5).fill(source), [null], ...[
  {id: "../private"}, {citation: 0}, {citation: 5}, {citation: 1.5}, {title: ""}, {title: "x".repeat(501)},
  {location: ""}, {location: "x".repeat(2001)}, {url: "javascript:alert(1)"}, {url: "/sources/other"},
  {url: "https://learn.microsoft.com.evil.example/en-us/azure/search"}, {excerpt: undefined}, {excerpt: ""},
  {excerpt: "x".repeat(401)}, {excerpt: "\ud800"}, {id: 1}, {title: 1}, {location: 1}, {url: 1},
].map(change => [{...source,...change}]), [source,source]])("reject unsafe citation metadata %#", async sources => {
  reply({text:"Answer",usage:{input_tokens:1,output_tokens:1,embedding_tokens:1},sources});
  await expect(query(config,"token","question")).rejects.toThrow("Invalid model response");
});
test.each([undefined,null,-1,1.5])("reject invalid embedding usage %s", async embedding_tokens => {
  reply({text:"Answer",usage:{input_tokens:1,output_tokens:1,embedding_tokens},sources:[]});
  await expect(query(config,"token","question")).rejects.toThrow("Invalid model response");
});
