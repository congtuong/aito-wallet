"""The MCP server instance.

Lives in its own module so that ``courtpay_mcp.main`` (which mounts the HTTP
app) and the per-domain tool modules (which register their tools on the
server) can import it without a circular import.
"""

from mcp.server.mcpserver import MCPServer

mcp = MCPServer("badminton-tools")
