# Connect an AI agent to live odds with the Data MCP

TheRundown's hosted Data MCP server lets an AI client call the sports data API through tools: list sports and books, find events, and read main-line prices. This tutorial connects a client, then checks the endpoint from a short script.

**Plan:** the curated tools used here (`list_sports`, `list_affiliates`, `list_markets`, `list_events`, `get_main_lines`) are listed as Free and above in the docs; live markets and props need Starter or above, and `list_futures` needs Ultra or above. See the [Data MCP page](https://docs.therundown.io/data-mcp.md) and [Rate Limits by Plan](https://docs.therundown.io/rate-limits.md). Every tool call can use data points, so keep requests narrow.

Docs: [Data MCP](https://docs.therundown.io/data-mcp.md) | [API overview](https://therundown.io/api)

## The endpoint

```text
https://mcp.therundown.io/mcp
```

- POST-only Streamable HTTP. A plain `GET` returns `405`.
- Authenticate with the `X-TheRundown-Key` header (the recommended form). Send the key in exactly one header.
- `initialize` and `tools/list` work without a key. Product tool calls need one.
- Keep the key in an environment variable, never in a prompt, a URL or a committed file. These configs read `THERUNDOWN_API_KEY` from the environment that launches the client.

```bash
read -rs THERUNDOWN_API_KEY && export THERUNDOWN_API_KEY
```

## Client configuration

Snippets as shown in the [Data MCP docs](https://docs.therundown.io/data-mcp.md).

**Claude Code** (`.mcp.json` in your project):

```json
{
  "mcpServers": {
    "therundown-data": {
      "type": "http",
      "url": "https://mcp.therundown.io/mcp",
      "headers": {
        "X-TheRundown-Key": "${THERUNDOWN_API_KEY}"
      }
    }
  }
}
```

**Cursor**:

```json
{
  "mcpServers": {
    "therundown-data": {
      "url": "https://mcp.therundown.io/mcp",
      "headers": {
        "X-TheRundown-Key": "${env:THERUNDOWN_API_KEY}"
      }
    }
  }
}
```

**Codex** (`~/.codex/config.toml`):

```toml
[mcp_servers.therundown-data]
url = "https://mcp.therundown.io/mcp"
env_http_headers = { "X-TheRundown-Key" = "THERUNDOWN_API_KEY" }
```

**Any other client that supports remote Streamable HTTP servers.** Point it at the URL above and add one request header, `X-TheRundown-Key`, with your key. For example, VS Code (user `mcp.json`) prompts for the key instead of reading the environment:

```json
{
  "inputs": [
    {
      "type": "promptString",
      "id": "therundown-api-key",
      "description": "TheRundown Product API key",
      "password": true
    }
  ],
  "servers": {
    "therundownData": {
      "type": "http",
      "url": "https://mcp.therundown.io/mcp",
      "headers": {
        "X-TheRundown-Key": "${input:therundown-api-key}"
      }
    }
  }
}
```

Do not call the endpoint from a web page: requests with a foreign `Origin` are rejected, and a page would expose your key.

## Check the endpoint with `mcp_quickcheck.py`

The script speaks plain JSON-RPC over HTTP using the Python standard library, so there is nothing to install.

```bash
export THERUNDOWN_API_KEY='<your API key>'
python mcp_quickcheck.py
```

It does three things:

1. `initialize` (no key), and prints the server name and version.
2. `tools/list` (no key), and prints **how many tools the live server advertises**.
3. `tools/call` for `list_affiliates` with your key, and prints a trimmed result: the number of books, the source URL, the retrieval time and the first five books.

Real output is in [`sample-output.txt`](./sample-output.txt). The live server advertised 80 tools in that run, and version 0.4.0. Tool counts can change as tools are added, so the script reports whatever the server says at that moment instead of a fixed number.

`list_affiliates` is read-only and cheap, which makes it a good first call. Each result carries `source_url`, `retrieved_at` and `usage`; `retrieved_at` is when the request was made, not how fresh a price is. Use a price's own `updated_at` for freshness.

## Ask your agent

Once the server is connected, try these prompts. Tool names are the curated ones from the docs.

1. **"List the sports TheRundown supports and find the NBA."**
   The agent calls `list_sports` and picks the NBA id (4).

2. **"What books can I compare, and which ids do they use?"**
   The agent calls `list_affiliates`, then uses the returned `affiliate_id` values as filters later.

3. **"Show tonight's NBA games with moneyline, spread and total from DraftKings and FanDuel."**
   The agent calls `list_events` with `sport_id` 4, today's US Eastern date, `offset` 300 (minutes behind UTC, so the day starts at midnight Eastern standard time), `market_ids` `[1, 2, 3]` and `affiliate_ids` `[19, 23]`.

4. **"For the Houston game, show each book's main line with the update time, and say if anything is missing."**
   The agent resolves the event id with `list_events`, then calls `get_main_lines` for that `event_id`. It should report empty results as empty rather than guessing prices.

A good agent also states the date it used, quotes `updated_at` for each price, and keeps sportsbook and prediction-market prices separate. The server's own instructions ask for the same.

## Limits to know

- One request in flight per key, a 20-second request deadline, and a 64 KiB request body cap on the hosted endpoint. A busy server returns `429` with `Retry-After`.
- Pagination inside a tool refetches data and uses data points each time.
- Tools are read-only. Nothing here places a bet or changes an account.

## Next steps

- [Data MCP: tool reference](https://docs.therundown.io/data-mcp.md)
- [Build with AI](https://therundown.io/build-with-ai)
- [Authentication](https://docs.therundown.io/authentication.md)
