"""Check the hosted TheRundown Data MCP endpoint with plain JSON-RPC over HTTP.

    export THERUNDOWN_API_KEY='<your API key>'
    python mcp_quickcheck.py

Steps:
  1. initialize          (keyless)
  2. tools/list          (keyless) and print how many tools the server advertises
  3. tools/call list_affiliates with your key, and print a trimmed result

Standard library only. The endpoint is POST-only Streamable HTTP.
"""
import json
import os
import sys
import urllib.error
import urllib.request

ENDPOINT = "https://mcp.therundown.io/mcp"


def rpc(method, params=None, req_id=1, token=None):
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
    }
    if token:
        headers["X-TheRundown-Key"] = token
    body = {"jsonrpc": "2.0", "id": req_id, "method": method}
    if params is not None:
        body["params"] = params
    req = urllib.request.Request(ENDPOINT, json.dumps(body).encode(), headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            status, text = resp.status, resp.read().decode()
    except urllib.error.HTTPError as err:
        status, text = err.code, err.read().decode()
    # A server may answer with a single JSON object or one SSE "data:" event.
    if text.startswith("event:") or text.startswith("data:"):
        text = next(line[5:].strip() for line in text.splitlines() if line.startswith("data:"))
    return status, json.loads(text)


def main():
    key = os.environ.get("THERUNDOWN_API_KEY")
    if not key:
        sys.exit("Set THERUNDOWN_API_KEY first; see https://docs.therundown.io/data-mcp")

    status, init = rpc("initialize", {
        "protocolVersion": "2025-06-18",
        "capabilities": {},
        "clientInfo": {"name": "mcp-quickcheck", "version": "0.1"},
    })
    info = init["result"]["serverInfo"]
    print(f"initialize   HTTP {status}  server {info['name']} {info['version']}  endpoint {ENDPOINT}")

    status, listed = rpc("tools/list", req_id=2)
    tools = listed["result"]["tools"]
    print(f"tools/list   HTTP {status}  {len(tools)} tools advertised by the live server")
    print("  first five: " + ", ".join(t["name"] for t in tools[:5]))

    status, called = rpc("tools/call", {"name": "list_affiliates", "arguments": {}}, req_id=3, token=key)
    if "error" in called:
        sys.exit(f"tools/call   HTTP {status}  error: {called['error'].get('message')}")
    payload = json.loads(called["result"]["content"][0]["text"])
    affiliates = payload["data"]["affiliates"]
    print(f"tools/call   HTTP {status}  list_affiliates -> {len(affiliates)} books")
    print(f"  source_url   {payload['source_url']}")
    print(f"  retrieved_at {payload['retrieved_at']}")
    for a in affiliates[:5]:
        print(f"  {a['affiliate_id']:>3}  {a['affiliate_name']}")
    print(f"  ... {max(0, len(affiliates) - 5)} more")


if __name__ == "__main__":
    main()
