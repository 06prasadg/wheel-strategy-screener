@echo off
wsl.exe -e bash -lc "cd '/mnt/c/Users/prasa/OneDrive/Claude_Analysis/Wheel_Strategy_Screener' && ./venv/bin/python3 validate_finalists.py >> run_validate.log 2>&1"
