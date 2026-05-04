from apscheduler.schedulers.blocking import BlockingScheduler
from agents.agent1_discovery import run_agent1
from agents.agent2_email_hunter import run_agent2
from agents.agent3_outreach import run_agent3
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

scheduler = BlockingScheduler(timezone="Europe/Warsaw")

# Agent 1 — co poniedziałek 8:00 (nowe leady)
scheduler.add_job(run_agent1, "cron", day_of_week="mon", hour=8, minute=0)

# Agent 2 — codziennie 9:00 (szukaj emaili)
scheduler.add_job(run_agent2, "cron", hour=9, minute=0)

# Agent 3 — codziennie 10:00 (wysyłaj maile)
scheduler.add_job(run_agent3, "cron", hour=10, minute=0)

if __name__ == "__main__":
    logger.info("Scheduler started — Ctrl+C to stop")
    scheduler.start()