@echo off
wsl.exe -e bash -lc "cd '/mnt/c/Users/prasa/OneDrive/Claude_Analysis/Wheel_Strategy_Screener' && ./venv/bin/python3 screen_and_backtest.py >> run_weekly.log 2>&1"
