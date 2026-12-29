import json
import os
import time
from pathlib import Path
from threading import Lock
from typing import TypedDict

import psycopg
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from langgraph.graph import StateGraph, START, END
from openai import OpenAI
from psycopg.types.json import Jsonb

from market import read_market

app = FastAPI(title="Reserve Lens")
lock = Lock()
cache = {}


class State(TypedDict, total=False):
    market: dict
    buffer: float
    change: float
    status: str
    summary: str
    source: str


def assess(state: State):
    m = state["market"]
    h = m["history"]
    buffer = 100 * m["cash"] / m["supply"]
    change = 100 * (h[-1]["tvl"] - h[-8]["tvl"]) / h[-8]["tvl"]
    status = (
        "Critical"
        if buffer < 5
        else "Watch"
        if buffer < 15 or change <= -20
        else "Normal"
    )
    return dict(
        buffer=buffer,
        change=change,
        status=status,
        source="Rules",
        summary=f"Cash covers {buffer:.1f}% of deposits. A simultaneous redemption above "
        f"that share would exceed idle USDC. TVL moved {change:+.1f}% over seven intervals.",
    )


def narrate(state: State):
    if not os.getenv("OPENAI_API_KEY"):
        return {}
    try:
        facts = {k: state[k] for k in ("buffer", "change", "status")}
        facts["apy"] = state["market"]["history"][-1]["apy"]
        result = OpenAI(timeout=10, max_retries=0).responses.create(
            model=os.getenv("OPENAI_MODEL") or "gpt-4.1-mini",
            store=False,
            instructions="Write two concise sentences on Aave USDC withdrawal liquidity. "
            "buffer is idle cash as percent of deposits, change is TVL percent over seven "
            "intervals, apy is percent. Use only supplied facts. No forecasts or advice.",
            input=json.dumps(facts),
        )
        if result.output_text.strip():
            return dict(summary=result.output_text.strip(), source="OpenAI")
    except Exception:
        pass
    return {"source": "Rules · AI unavailable"}


graph = StateGraph(State)
graph.add_node("assess", assess)
graph.add_node("narrate", narrate)
graph.add_edge(START, "assess")
graph.add_edge("assess", "narrate")
graph.add_edge("narrate", END)
workflow = graph.compile()


def archive(report):
    with psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=4) as db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS snapshots (block bigint PRIMARY KEY, report jsonb NOT NULL)"
        )
        db.execute(
            "INSERT INTO snapshots VALUES (%s,%s) ON CONFLICT DO NOTHING",
            (report["market"]["block"], Jsonb(report)),
        )


@app.get("/api/report")
def report(live: bool = False):
    with lock:
        if live in cache and time.monotonic() < cache[live][0]:
            return cache[live][1]
        try:
            market = (
                read_market() if live else json.loads(Path("sample.json").read_text())
            )
            data = workflow.invoke({"market": market})
        except Exception:
            raise HTTPException(
                503, "Market data unavailable. Retry or switch to the saved snapshot."
            )
        data["archive"] = "Off"
        if live and os.getenv("DATABASE_URL"):
            try:
                archive(data)
                data["archive"] = "Saved"
            except psycopg.Error:
                data["archive"] = "Unavailable"
        cache[live] = (time.monotonic() + 300, data)
        return data


if Path("dist").exists():
    app.mount("/", StaticFiles(directory="dist", html=True))
