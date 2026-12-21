## MCP Server

Twiggy Genie exposes its commerce tools through an authenticated
Streamable HTTP MCP server.

Endpoint:

`http://localhost:8000/mcp`

### Obtaining an evaluation token

Send a POST request to `/api/eval/token` with the following
JSON body:

```json
{
  "diet": "veg",
  "allergens": ["peanut"],
  "city": "Bengaluru",
  "budget": 500
}
```

The endpoint creates a fresh user and returns an access token.

Connect an MCP-capable client using:

- Transport: Streamable HTTP
- URL: http://localhost:8000/mcp
- Authorization: Bearer YOUR_TOKEN

### Available tools

- search_restaurants
- get_menu