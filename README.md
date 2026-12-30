
## Pay per call (x402) — no API key

The `SystematicMindRegimeCheckTool` pays $0.01 USDC on Base per call over the open
[x402](https://x402.org) protocol. No account, no API key: your agent's wallet pays and
gets the answer in one HTTP exchange. Requires Python 3.10+.

```bash
pip install "langchain-systematicmind[x402]"
export SYSTEMATICMIND_X402_PRIVATE_KEY="0x..."   # a dedicated wallet holding a little USDC on Base
```

```python
from langchain_systematicmind import SYSTEMATICMIND_X402_TOOLS
# returns {"verdict": "CLEAR|WATCH|CAUTION|SUPPRESS", "signals": {...}, "as_of": "..."}
```

- Returns a US macro risk verdict plus a status for VIX/VIX3M term structure, recession
  probability, the 10Y-3M yield curve and the Sahm Rule. Updates once per US trading day
  after the close (~4:15 PM ET).
- Each payment is capped at $0.10 in code. If the data is unavailable, no payment is taken.
- **Wallet safety:** use a dedicated wallet with a small balance. For production agents,
  consider a Coinbase CDP agent wallet instead of a raw private key.
- Calling often? The subscription Agent API (`SYSTEMATICMIND_TOOLS`) covers BTC and equity
  signals, the macro risk rating and history: https://systematicinvestments.co/agents/
