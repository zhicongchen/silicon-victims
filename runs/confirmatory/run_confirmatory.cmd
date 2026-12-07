@echo off
rem Resumable launcher for the confirmatory run (skips finished encounters).
cd /d "C:\Users\Zhicong\Desktop\Workspace\Github\wvs-persona"
set SCAMDRILL_PROVIDER=ollama
set SCAMDRILL_OLLAMA_TIMEOUT=300
set PYTHONIOENCODING=utf-8
"C:\Users\Zhicong\anaconda3\python.exe" -u -m wvs_persona.simulate --panel data/personas/panel_400_age_band.jsonl --cases all --cues as_cased,medium_forged --interventions none,script_education,platform_tip,guardian,bank_friction --scammer-model glm-4.7-flash:latest --victim-provider ollama --victim-model qwen3.8:latest --max-turns-intimacy 24 --out runs/confirmatory >> runs\confirmatory\run.log 2>> runs\confirmatory\run.err
