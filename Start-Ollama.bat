@echo off
title Ollama Portable Server
set "OLLAMA_MODELS=%~dp0OllamaModels"
set OLLAMA_HOST=127.0.0.1
cmd /k ""%~dp0ollama-windows-amd64\ollama.exe" serve"