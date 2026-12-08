@echo off
title Ollama Portable Server
set OLLAMA_MODELS=D:\Sysmaqs\ChessProject\OllamaModels
set OLLAMA_HOST=127.0.0.1
cmd /k "D:\Sysmaqs\ChessProject\ollama-windows-amd64\ollama.exe serve"