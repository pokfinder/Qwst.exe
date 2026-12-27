"""Read-only MCP capability discovery. No wallet or transaction operations."""
import json
import urllib.request

ENDPOINT = "https://leanclient.app/mcp"

def request(method, params, request_id=None, session=None, version=None):
    body = {"jsonrpc": "2.0", "method": method, "params": params}
    if request_id is not None:
        body["id"] = request_id
    headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
    if session:
        headers["Mcp-Session-Id"] = session
    if version:
        headers["MCP-Protocol-Version"] = version
    req = urllib.request.Request(ENDPOINT, data=json.dumps(body).encode(), headers=headers)
    with urllib.request.urlopen(req, timeout=12) as response:
        raw = response.read(1000001)
        if len(raw) > 1000000:
            raise ValueError("Response exceeds limit")
        sid = response.headers.get("Mcp-Session-Id", session)
        if request_id is None:
            return {}, sid
        if "text/event-stream" in response.headers.get("Content-Type", ""):
            messages = [json.loads(line[5:].strip()) for line in raw.decode().splitlines() if line.startswith("data:")]
            data = next(m for m in messages if m.get("id") == request_id)
        else:
            data = json.loads(raw)
        if data.get("id") != request_id or "error" in data:
            raise ValueError("MCP request failed")
        return data["result"], sid

def probe():
    init, session = request("initialize", {"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"qwst-discovery","version":"0.0.2"}}, 1)
    version = init["protocolVersion"]
    request("notifications/initialized", {}, session=session, version=version)
    result, session = request("tools/list", {}, 2, session, version)
    tool = next((t for t in result.get("tools", []) if t.get("name") == "list_bounties"), None)
    if tool is None:
        raise ValueError("Proof directory tool not advertised")
    schema = tool.get("inputSchema", {})
    if schema.get("required"):
        raise ValueError("Proof directory requires schema review")
    result, _ = request("tools/call", {"name":"list_bounties","arguments":{}}, 3, session, version)
    if result.get("isError"):
        raise ValueError("Proof directory returned an error")
    return result

if __name__ == "__main__":
    result = probe()
    print(json.dumps({"source":"Lean Client","status":"response_received","publication":"manual_review_required","response":result}))
