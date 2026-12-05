"""The shop's own system, as a tiny MCP server: the official coupon rules and GST rates.
Kaarigar can ask it questions; it can't change anything. Run by Kaarigar from .kaarigar/mcp.json."""
from mcp.server.mcpserver import MCPServer

server = MCPServer("kirana-ops")

COUPONS = {
    "FIRST50": "Flat ₹50 off when the subtotal is ₹300 or more (₹300 itself qualifies).",
    "CHAI10": "10% off the subtotal, capped at ₹100 per bill.",
}
GST = {"atta": 0, "rice": 0, "milk": 0, "tea": 5, "sugar": 5, "biscuits": 18, "soap": 18, "chocolate": 18}


@server.tool()
def coupon_rules(code: str = "") -> str:
    """The official rule for a coupon code, or all rules if no code is given."""
    if code:
        return COUPONS.get(code.upper(), f"no coupon called {code}")
    return "\n".join(f"{k}: {v}" for k, v in COUPONS.items())


@server.tool()
def gst_rate(item: str) -> str:
    """The GST percentage for a grocery item."""
    rate = GST.get(item.lower())
    return f"{item}: {rate}% GST" if rate is not None else f"{item}: not in the GST table"


if __name__ == "__main__":
    server.run()
