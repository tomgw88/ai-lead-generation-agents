import logging
import sys

from fastapi import FastAPI, BackgroundTasks
from database import init_database, get_stats
from config import config
from agents.agent1_discovery import run_agent1
from agents.agent2_email_hunter import run_agent2
from agents.agent3_outreach import run_agent3

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("lead_gen.log", encoding="utf-8"),
    ]
)

app = FastAPI(
    title="NovaSol — Lead Gen",
    description="Automatyczne leady: obiekty z basenem i aneksem kuchennym",
    version="1.0.0",
)


@app.on_event("startup")
def startup():
    missing = config.validate()
    if missing:
        logging.warning(f"Brakuje zmiennych w .env: {missing}")
    init_database()
    logging.info("NovaSol started")


@app.get("/")
def root():
    return {"status": "ok", "app": "NovaSol Lead Gen v1.0"}


@app.get("/stats")
def stats():
    """Statystyki pipeline — ile leadów, maili, wysyłek."""
    return get_stats()


@app.post("/run/agent1")
def trigger_agent1(background_tasks: BackgroundTasks):
    """Uruchamia Agent 1 (discovery) w tle."""
    background_tasks.add_task(run_agent1)
    return {"status": "started", "agent": "agent1_discovery"}


@app.post("/run/agent2")
def trigger_agent2(background_tasks: BackgroundTasks):
    """Uruchamia Agent 2 (email hunter) w tle."""
    background_tasks.add_task(run_agent2)
    return {"status": "started", "agent": "agent2_email_hunter"}


@app.post("/run/agent3")
def trigger_agent3(background_tasks: BackgroundTasks):
    """Uruchamia Agent 3 (outreach) w tle."""
    background_tasks.add_task(run_agent3)
    return {"status": "started", "agent": "agent3_outreach"}


@app.post("/run/all")
def trigger_all(background_tasks: BackgroundTasks):
    """Uruchamia pełny pipeline sekwencyjnie w tle."""
    def pipeline():
        run_agent1()
        run_agent2()
        run_agent3()
    background_tasks.add_task(pipeline)
    return {"status": "started", "pipeline": "full"}