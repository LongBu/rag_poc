"""The fixed read-only subset of GitHub's Streamable HTTP MCP interface."""

import json
import re
from time import monotonic

import httpx

ENDPOINT = "https://api.githubcopilot.com/mcp/x/pull_requests/readonly"
MAX_RESPONSE_BYTES = 256 * 1024
PROTOCOL = "2025-03-26"


class ReviewError(Exception):
    def __init__(self, message, status=502):
        super().__init__(message)
        self.status = status


def remaining(deadline):
    seconds = deadline - monotonic()
    if seconds <= 0:
        raise ReviewError("Review timed out", 504)
    return seconds


def rpc(client, deadline, method, params=None, request_id=None):
    message = {"jsonrpc": "2.0", "method": method}
    if params is not None:
        message["params"] = params
    if request_id is not None:
        message["id"] = request_id
    with client.stream("POST", ENDPOINT, json=message, timeout=min(4, remaining(deadline))) as response:
        if response.status_code == 429:
            raise ReviewError("GitHub rate limit reached. Try again later.", 429)
        if not response.is_success:
            raise ReviewError("GitHub could not return the pull request")
        if request_id is None:
            return response.headers
        data = bytearray()
        received = 0
        for chunk in response.iter_bytes():
            received += len(chunk)
            remaining(deadline)
            data.extend(chunk)
            if received > MAX_RESPONSE_BYTES:
                raise ReviewError("GitHub response exceeded the review limit")
            if response.headers.get("Content-Type", "").startswith("text/event-stream"):
                normalized = bytes(data).replace(b"\r\n", b"\n")
                events = normalized.split(b"\n\n")
                for event in events[:-1]:
                    body = b"\n".join(line[5:].lstrip() for line in event.split(b"\n") if line.startswith(b"data:"))
                    if body:
                        envelope = json.loads(body)
                        if envelope.get("id") == request_id:
                            return envelope["result"], response.headers
                if len(events) > 1:
                    data = bytearray(events[-1])
        envelope = json.loads(data)
        if envelope.get("id") != request_id:
            raise ReviewError("GitHub returned an unexpected response")
        return envelope["result"], response.headers


def identity(text, owner, repo):
    data = json.loads(text)
    name = data["base"]["repo"]["full_name"]
    base, head = data["base"]["sha"], data["head"]["sha"]
    if name.casefold() != f"{owner}/{repo}".casefold():
        raise ReviewError("GitHub returned a different repository")
    if not all(isinstance(sha, str) and re.fullmatch(r"[0-9a-f]{40}", sha) for sha in (base, head)):
        raise ReviewError("GitHub returned invalid PR revisions")
    head_repo = data["head"].get("repo")
    head_name = head_repo.get("full_name") if isinstance(head_repo, dict) else None
    if not isinstance(head_name, str) or not re.fullmatch(r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+", head_name):
        head_name = None
    return name, base, head, head_name


def pull_request(owner, repo, number, token, deadline, transport=None):
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/json, text/event-stream"}
    try:
        with httpx.Client(headers=headers, follow_redirects=False, trust_env=False, transport=transport) as client:
            setup, headers = rpc(client, deadline, "initialize", {
                "protocolVersion": PROTOCOL, "capabilities": {},
                "clientInfo": {"name": "private-bedrock-chat", "version": "0.1.0"},
            }, 1)
            client.headers["MCP-Protocol-Version"] = setup["protocolVersion"]
            if "Mcp-Session-Id" in headers:
                client.headers["Mcp-Session-Id"] = headers["Mcp-Session-Id"]
            rpc(client, deadline, "notifications/initialized")

            def read(method, request_id):
                result, _ = rpc(client, deadline, "tools/call", {
                    "name": "pull_request_read",
                    "arguments": {"method": method, "owner": owner, "repo": repo, "pullNumber": number},
                }, request_id)
                content = result["content"]
                if result.get("isError") or len(content) != 1 or content[0]["type"] != "text":
                    raise ReviewError("GitHub could not return the pull request")
                return content[0]["text"]

            before = identity(read("get", 2), owner, repo)
            diff = read("get_diff", 3)
            if not isinstance(diff, str):
                raise ReviewError("GitHub returned an invalid diff")
            if identity(read("get", 4), owner, repo) != before:
                raise ReviewError("The pull request changed during review. Try again.", 409)
            return before, diff
    except httpx.TimeoutException:
        raise ReviewError("GitHub request timed out", 504) from None
    except (httpx.HTTPError, AttributeError, KeyError, ValueError, TypeError, IndexError):
        raise ReviewError("GitHub returned an invalid response") from None
