import asyncio
import json
import shutil
import sys
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException

app = FastAPI(title="Scrapy + FastAPI Scraper")

RESULTS_FILE = Path("results.json")
crawl_process: Optional[asyncio.subprocess.Process] = None

# Resolve the scrapy executable from the same environment as the running Python
SCRAPY_BIN = shutil.which("scrapy", path=str(Path(sys.executable).parent))


@app.post("/crawl")
async def start_crawl():
    """Trigger a Scrapy crawl as a background subprocess."""
    global crawl_process

    # Don't start a new crawl if one is already running
    if crawl_process is not None and crawl_process.returncode is None:
        raise HTTPException(status_code=409, detail="A crawl is already running")

    # Remove old results so the new crawl starts fresh
    if RESULTS_FILE.exists():
        RESULTS_FILE.unlink()

    crawl_process = await asyncio.create_subprocess_exec(
        SCRAPY_BIN, "crawl", "quotes", "-o", str(RESULTS_FILE),
    )

    return {"status": "started", "pid": crawl_process.pid}


@app.get("/status")
async def get_status():
    """Check whether a crawl is currently running."""
    if crawl_process is None:
        return {"status": "idle"}

    if crawl_process.returncode is None:
        return {"status": "running", "pid": crawl_process.pid}

    return {"status": "finished", "exit_code": crawl_process.returncode}


@app.get("/results")
async def get_results():
    """Return the scraped quotes from the most recent crawl."""
    if not RESULTS_FILE.exists():
        raise HTTPException(status_code=404, detail="No results yet — run POST /crawl first")

    try:
        data = json.loads(RESULTS_FILE.read_text())
    except json.JSONDecodeError:
        raise HTTPException(status_code=422, detail="Results file is not valid JSON (crawl may still be running)")

    return {"count": len(data), "results": data}
