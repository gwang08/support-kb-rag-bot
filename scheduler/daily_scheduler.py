"""Lightweight daily scheduler, managed by PM2 (PM2 watches this process, not the Docker job).

Every day at SCHEDULE_HOUR:SCHEDULE_MINUTE (server local time) it runs the one-shot
Docker container once. Guarantees:
- No overlap: a lock file prevents a second run while one is active.
- Failure handling: Docker non-zero exit or timeout is recorded, not retried in a loop.
- Persistent history: one JSON line per run in logs/runs.jsonl.
"""

import json
import os
import subprocess
import time
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOG_DIR = ROOT / "logs"
RUNS_LOG = LOG_DIR / "runs.jsonl"
LOCK_FILE = LOG_DIR / "job.lock"
IMAGE = os.environ.get("JOB_IMAGE", "support-kb-rag-bot:latest")
ENV_FILE = os.environ.get("JOB_ENV_FILE", str(ROOT / ".env"))
DATA_VOLUME = os.environ.get("JOB_DATA_VOLUME", f"{ROOT / 'data'}:/app/data")
HOUR = int(os.environ.get("SCHEDULE_HOUR", "2"))
MINUTE = int(os.environ.get("SCHEDULE_MINUTE", "0"))
TIMEOUT_S = int(os.environ.get("JOB_TIMEOUT_S", "3600"))


def next_run(now: datetime) -> datetime:
    target = now.replace(hour=HOUR, minute=MINUTE, second=0, microsecond=0)
    return target if target > now else target + timedelta(days=1)


def record(entry: dict) -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    with RUNS_LOG.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    print(json.dumps(entry, ensure_ascii=False), flush=True)


def acquire_lock() -> bool:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(LOCK_FILE, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        return False
    os.write(fd, str(os.getpid()).encode())
    os.close(fd)
    return True


def release_lock() -> None:
    LOCK_FILE.unlink(missing_ok=True)


def run_job() -> None:
    started = datetime.now().astimezone()
    if not acquire_lock():
        record({"event": "skipped_overlap", "ts": started.isoformat(timespec="seconds")})
        return
    entry = {"event": "job", "started": started.isoformat(timespec="seconds")}
    try:
        cmd = ["docker", "run", "--rm", "--env-file", ENV_FILE, "-v", DATA_VOLUME, IMAGE]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=TIMEOUT_S)
        entry["exit_code"] = proc.returncode
        entry["status"] = "success" if proc.returncode == 0 else "failure"
        # Keep the last lines of the job output (JSON logs) for quick diagnosis.
        entry["tail"] = (proc.stdout or "").strip().splitlines()[-3:]
        if proc.returncode != 0:
            entry["stderr_tail"] = (proc.stderr or "").strip().splitlines()[-3:]
    except subprocess.TimeoutExpired:
        entry["status"] = "timeout"
    except FileNotFoundError:
        entry["status"] = "docker_not_found"
    finally:
        release_lock()
        entry["finished"] = datetime.now().astimezone().isoformat(timespec="seconds")
        record(entry)


def main() -> None:
    record({"event": "scheduler_started", "next_run": next_run(datetime.now().astimezone()).isoformat(timespec="seconds")})
    while True:
        target = next_run(datetime.now().astimezone())
        time.sleep(max(1.0, (target - datetime.now().astimezone()).total_seconds()))
        run_job()


if __name__ == "__main__":
    main()
