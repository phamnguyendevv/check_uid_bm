@echo off
setlocal
cd /d "%~dp0"

".venv\Scripts\python.exe" "masothue_crawler.py" ^
  --hanoi-haiphong ^
  --discover-areas ^
  --pages 5 ^
  --area-pages 1 ^
  --fetch-details ^
  --include-related ^
  --stop-when-page-known ^
  --delay-min 3 ^
  --delay-max 8 ^
  --output "data\masothue_hanoi_haiphong_daily.csv" ^
  --log-file "logs\masothue_daily.log" ^
  --i-have-permission

endlocal
