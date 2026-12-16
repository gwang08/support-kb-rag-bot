// PM2 config for the isolated kb-sync project only. Do NOT merge into other PM2 ecosystems.
// PM2 supervises the lightweight scheduler; the Docker job itself runs once per day.
const path = require("path");

const ROOT = __dirname;

module.exports = {
  apps: [
    {
      name: "support-kb-scheduler",
      script: path.join(ROOT, "scheduler", "daily_scheduler.py"),
      interpreter: "python3",
      cwd: ROOT,
      autorestart: true,
      max_restarts: 10,
      min_uptime: "30s",
      restart_delay: 5000,
      watch: false,
      time: true, // prefix PM2 log lines with timestamps
      out_file: path.join(ROOT, "logs", "scheduler.out.log"),
      error_file: path.join(ROOT, "logs", "scheduler.err.log"),
      merge_logs: false,
      env: {
        SCHEDULE_HOUR: "2",
        SCHEDULE_MINUTE: "0",
        JOB_IMAGE: "support-kb-rag-bot:latest",
        JOB_ENV_FILE: path.join(ROOT, ".env"),
        JOB_DATA_VOLUME: path.join(ROOT, "data") + ":/app/data",
      },
    },
  ],
};
