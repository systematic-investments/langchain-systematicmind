"""
langchain_systematicmind/tools.py

SystematicMind Signal Intelligence tools for LangChain agents.

Tools:
    SystematicMindSignalsTool   — real-time BTC + equity signals
    SystematicMindMacroTool     — macro risk + FRED yield curve
    SystematicMindHistoryTool   — paginated signal history

Usage:
    from langchain_systematicmind import SYSTEMATICMIND_TOOLS

    agent = initialize_agent(
        tools=SYSTEMATICMIND_TOOLS,
        llm=ChatOpenAI(model="gpt-4o"),
        agent=AgentType.OPENAI_FUNCTIONS,
    )
"""

from __future__ import annotations

import os
from typing import Optional, Type

import requests
from langchain.tools import BaseTool
from pydantic import BaseModel, Field

# ── CONFIG ─────────────────────────────────────────────────────────────────────
_BASE_URL = "https://systematicinvestments.co/agent/v1"
_TIMEOUT  = 10


def _api_key() -> str:
    key = os.environ.get("SYSTEMATICMIND_API_KEY", "")
    if not key:
        raise EnvironmentError(
            "SYSTEMATICMIND_API_KEY environment variable is not set. "
            "Get a key at https://systematicinvestments.co"
        )
    return key


def _headers() -> dict:
    return {"Authorization": f"Bearer {_api_key()}"}


# ── INPUT SCHEMAS ──────────────────────────────────────────────────────────────

class SignalsInput(BaseModel):
    signal_type: Optional[str] = Field(
        default=None,
        description=(
            "Filter by signal type. "
            "Options: BTC_PRESSURE, EQUITY_ACCUMULATION. "
            "Omit to receive all types."
        ),
    )
    limit: Optional[int] = Field(
        default=10,
        ge=1,
        le=50,
        description="Number of signals to return (1–50, default 10).",
    )


class MacroInput(BaseModel):
    pass


class HistoryInput(BaseModel):
    signal_type: Optional[str] = Field(
        default=None,
        description="BTC_PRESSURE or EQUITY_ACCUMULATION.",
    )
    ticker: Optional[str] = Field(
        default=None,
        description="Filter equity signals by ticker, e.g. NVDA.",
    )
    timeframe: Optional[str] = Field(
        default=None,
        description="BTC candle timeframe: 1H, 4H, 1D, or 1W.",
    )
    limit: Optional[int] = Field(
        default=50,
        ge=1,
        le=200,
        description="Results per page (1–200, default 50).",
    )
    cursor: Optional[str] = Field(
        default=None,
        description="Pagination cursor from a previous history response.",
    )


# ── TOOL: LATEST SIGNALS ───────────────────────────────────────────────────────

class SystematicMindSignalsTool(BaseTool):
    """Fetch real-time market signals from SystematicMind."""

    name: str = "systematicmind_signals"
    description: str = (
        "Fetch real-time market signals from SystematicMind Signal Intelligence. "
        "Returns BTC pressure classifications (ACCUMULATION, DISTRIBUTION, or NEUTRAL) "
        "across multiple timeframes, and equity accumulation scanner results for 29 tickers. "
        "Each signal includes a confidence score (0–1), an action hint "
        "(BUY, SELL, HOLD_OR_ADD, WATCHLIST, or AVOID), and a one-sentence "
        "LLM-enriched market context summary. "
        "Use this tool whenever you need current market signal state before "
        "making any trade-related or portfolio recommendations."
    )
    args_schema: Type[BaseModel] = SignalsInput

    def _run(
        self,
        signal_type: Optional[str] = None,
        limit: int = 10,
    ) -> str:
        params: dict = {"limit": limit}
        if signal_type:
            params["type"] = signal_type.upper()

        try:
            resp = requests.get(
                f"{_BASE_URL}/signals/latest",
                headers=_headers(),
                params=params,
                timeout=_TIMEOUT,
            )
            resp.raise_for_status()
        except requests.HTTPError as e:
            return f"SystematicMind API error {e.response.status_code}: {e.response.text[:200]}"
        except requests.RequestException as e:
            return f"SystematicMind connection error: {e}"

        data    = resp.json()
        signals = data.get("signals", [])

        if not signals:
            return "No signals available at this time."

        lines = [
            f"SystematicMind — {data.get('count', 0)} signals "
            f"as of {data.get('timestamp', 'unknown')}"
        ]
        for s in signals:
            if s["type"] == "BTC_PRESSURE":
                lines.append(
                    f"[BTC/{s.get('timeframe','?')}] {s['classification']} "
                    f"confidence={s['confidence']:.0%} action={s['action_hint']} "
                    f"price=${s.get('price', 0):,.0f} — {s.get('enrichment','')}"
                )
            elif s["type"] == "EQUITY_ACCUMULATION":
                lines.append(
                    f"[{s.get('ticker','?')}] {s['classification']} "
                    f"score={s.get('score','?')}/{s.get('score_max','?')} "
                    f"action={s['action_hint']} — {s.get('enrichment','')}"
                )
        return "\n".join(lines)

    async def _arun(self, *args, **kwargs) -> str:
        raise NotImplementedError("Async not supported. Use _run.")


# ── TOOL: MACRO RISK ───────────────────────────────────────────────────────────

class SystematicMindMacroTool(BaseTool):
    """Fetch the current macro risk rating and FRED yield curve data."""

    name: str = "systematicmind_macro"
    description: str = (
        "Fetch the current macro risk rating from SystematicMind. "
        "Returns an overall risk level (LOW, NEUTRAL, ELEVATED, or HIGH), "
        "a composite 0–100 risk score, live FRED Treasury yield curve data "
        "(2Y rate, 10Y rate, spread in basis points, inversion flag), "
        "and per-component ratings for BTC trend and equity breadth. "
        "Use before making portfolio-level, position-sizing, or "
        "risk-on/risk-off decisions."
    )
    args_schema: Type[BaseModel] = MacroInput

    def _run(self) -> str:
        try:
            resp = requests.get(
                f"{_BASE_URL}/macro/risk",
                headers=_headers(),
                timeout=_TIMEOUT,
            )
            resp.raise_for_status()
        except requests.HTTPError as e:
            return f"SystematicMind macro error {e.response.status_code}: {e.response.text[:200]}"
        except requests.RequestException as e:
            return f"SystematicMind connection error: {e}"

        d  = resp.json()
        yc = d.get("yield_curve", {})
        co = d.get("components", {})

        return (
            f"Macro Risk: {d.get('risk_rating','?')} "
            f"(score {d.get('risk_score','?')}/100)\n"
            f"Yield Curve: 2Y={yc.get('2y','?')}% | 10Y={yc.get('10y','?')}% | "
            f"Spread={yc.get('spread_bps','?')}bps | "
            f"Inverted={yc.get('inverted','?')}\n"
            f"Components — BTC: {co.get('btc_trend','?')} | "
            f"Equity Breadth: {co.get('equity_breadth','?')}\n"
            f"As of: {d.get('timestamp','?')}"
        )

    async def _arun(self, *args, **kwargs) -> str:
        raise NotImplementedError("Async not supported. Use _run.")


# ── TOOL: SIGNAL HISTORY ───────────────────────────────────────────────────────

class SystematicMindHistoryTool(BaseTool):
    """Retrieve historical signal data from SystematicMind."""

    name: str = "systematicmind_history"
    description: str = (
        "Retrieve historical signal data from SystematicMind for backtesting "
        "context, trend analysis, or pattern review. Supports filtering by "
        "signal type, equity ticker, and candle timeframe. Returns paginated "
        "results with a cursor for navigation. "
        "Use when you need signal history rather than current state — for example, "
        "to analyze how a ticker has been classified over the past 30 days, or to "
        "assess the recent track record of BTC signals on a given timeframe."
    )
    args_schema: Type[BaseModel] = HistoryInput

    def _run(
        self,
        signal_type: Optional[str] = None,
        ticker: Optional[str] = None,
        timeframe: Optional[str] = None,
        limit: int = 50,
        cursor: Optional[str] = None,
    ) -> str:
        params: dict = {"limit": limit}
        if signal_type: params["type"]      = signal_type.upper()
        if ticker:       params["ticker"]    = ticker.upper()
        if timeframe:    params["timeframe"] = timeframe.upper()
        if cursor:       params["cursor"]    = cursor

        try:
            resp = requests.get(
                f"{_BASE_URL}/signals/history",
                headers=_headers(),
                params=params,
                timeout=_TIMEOUT,
            )
            resp.raise_for_status()
        except requests.HTTPError as e:
            return f"SystematicMind history error {e.response.status_code}: {e.response.text[:200]}"
        except requests.RequestException as e:
            return f"SystematicMind connection error: {e}"

        data     = resp.json()
        signals  = data.get("signals", [])
        total    = data.get("total", 0)
        next_cur = data.get("next_cursor")

        if not signals:
            return "No historical signals found for those filters."

        lines = [
            f"SystematicMind History — {total} total signals, "
            f"showing {len(signals)}"
        ]
        for s in signals[:15]:
            date   = (s.get("generated_at") or "")[:10]
            detail = s.get("ticker", s.get("timeframe", ""))
            lines.append(
                f"{date} | {s['type']} {detail} | "
                f"{s['classification']} | {s['action_hint']}"
            )
        if len(signals) > 15:
            lines.append(f"... ({len(signals) - 15} more in this page)")
        if next_cur:
            lines.append(f"Next page cursor: {next_cur}")

        return "\n".join(lines)

    async def _arun(self, *args, **kwargs) -> str:
        raise NotImplementedError("Async not supported. Use _run.")


# ── TOOLKIT ────────────────────────────────────────────────────────────────────

SYSTEMATICMIND_TOOLS = [
    SystematicMindSignalsTool(),
    SystematicMindMacroTool(),
    SystematicMindHistoryTool(),
]


# ── PAY-PER-CALL (x402) ────────────────────────────────────────────────────────
# No API key: each call pays $0.01 USDC on Base from the agent's own wallet.
# Requires: pip install "langchain-systematicmind[x402]"  (Python 3.10+)

_X402_URL = "https://systematicinvestments.co/x402/regime-check"
_X402_MAX_ATOMIC = 100_000  # hard cap per payment: $0.10 (USDC has 6 decimals)


def _x402_session():
    key = os.environ.get("SYSTEMATICMIND_X402_PRIVATE_KEY", "")
    if not key:
        raise EnvironmentError(
            "SYSTEMATICMIND_X402_PRIVATE_KEY is not set. Set it to the private key of a "
            "wallet holding a little USDC on Base. Use a dedicated wallet with a small balance."
        )
    try:
        from eth_account import Account
        from x402 import max_amount, x402ClientSync
        from x402.http.clients import x402_requests
        from x402.mechanisms.evm import EthAccountSigner
        from x402.mechanisms.evm.exact.register import register_exact_evm_client
    except ImportError as e:
        raise ImportError(
            'Pay-per-call needs the x402 extra: pip install "langchain-systematicmind[x402]" '
            "(Python 3.10+)"
        ) from e
    client = x402ClientSync()
    register_exact_evm_client(client, EthAccountSigner(Account.from_key(key)))
    client.register_policy(max_amount(_X402_MAX_ATOMIC))
    return x402_requests(client)


class RegimeCheckInput(BaseModel):
    pass


class SystematicMindRegimeCheckTool(BaseTool):
    """US macro risk regime check, paid per call over x402 (no API key)."""

    name: str = "systematicmind_regime_check"
    description: str = (
        "US macro risk regime check. Returns a verdict (CLEAR, WATCH, CAUTION or SUPPRESS) "
        "plus a status for four inputs: VIX/VIX3M term structure, recession probability, "
        "10Y-3M yield curve and the Sahm Rule, with an as_of timestamp. Updates once per US "
        "trading day after the close (~4:15 PM ET). Call once before opening or adding "
        "risk-on US equity positions. Costs $0.01 USDC on Base per call."
    )
    args_schema: Type[BaseModel] = RegimeCheckInput

    def _run(self, **kwargs) -> str:
        try:
            resp = _x402_session().get(_X402_URL, timeout=60)
        except (EnvironmentError, ImportError) as e:
            return f"Error: {e}"
        except Exception as e:
            return f"Error: payment or request failed ({e}). Check the wallet holds USDC on Base."
        if resp.status_code == 200:
            return resp.text
        if resp.status_code == 402:
            return ("Error: payment was not accepted. The wallet may not hold enough USDC on "
                    "Base, or the price exceeded the $0.10 safety cap.")
        if resp.status_code == 503:
            return "Error: regime data is temporarily unavailable. No payment was taken; retry later."
        return f"Error: unexpected HTTP {resp.status_code}"


SYSTEMATICMIND_X402_TOOLS = [SystematicMindRegimeCheckTool()]
