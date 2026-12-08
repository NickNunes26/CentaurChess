# Centaur Chess: Distilled LLM Architecture Spec

This document outlines the architecture and starting codebase for your local, C#-driven chess analysis tool. It acts as the bridge between standard UCI engine calculations (Stockfish) and human-readable strategic analysis (Distilled LLM via Ollama).

## Architecture Overview

1.  **The Core:** A .NET 10 application managing the execution flow.
2.  **The Calculator (Stockfish):** Runs as a background process. Communicates via Standard I/O using the Universal Chess Interface (UCI) protocol.
3.  **The Explainer (Ollama + Distilled LLM):** Runs locally on port `11434`. Exposes a REST API to receive the board state, engine evaluation, and output the conceptual analysis.

## Prerequisites

* **.NET 10 SDK** installed.
* **Stockfish:** Download the latest compiled binary for your OS.
* **Ollama:** Installed and running locally.
* **The Model:** Pull a solid reasoning model. If you can't find the specific C1-4B weights formatted for Ollama yet, use a highly capable instruction model as your proxy: `ollama run llama3` or `ollama run mistral`.

---

## Part 1: The Stockfish Engine Wrapper (C#)

This handles the raw calculation. It starts the process, feeds it the FEN (Forsyth-Edwards Notation), and extracts the evaluation and best line.

```csharp
using System.Diagnostics;
using System.Text;

public class StockfishEngine : IDisposable
{
    private readonly Process _process;
    private readonly StringBuilder _outputBuffer = new();

    public StockfishEngine(string executablePath)
    {
        _process = new Process
        {
            StartInfo = new ProcessStartInfo
            {
                FileName = executablePath,
                UseShellExecute = false,
                RedirectStandardInput = true,
                RedirectStandardOutput = true,
                CreateNoWindow = true
            }
        };

        _process.OutputDataReceived += (sender, args) =>
        {
            if (args.Data != null)
                _outputBuffer.AppendLine(args.Data);
        };

        _process.Start();
        _process.BeginOutputReadLine();
        
        SendCommand("uci");
        SendCommand("isready");
    }

    public void SendCommand(string command)
    {
        _process.StandardInput.WriteLine(command);
    }

    public async Task<(string evaluation, string bestMove)> AnalyzePositionAsync(string fen, int depth = 15)
    {
        _outputBuffer.Clear();
        SendCommand($"position fen {fen}");
        SendCommand($"go depth {depth}");

        // Polling loop to wait for engine to finish calculating
        while (!_outputBuffer.ToString().Contains("bestmove"))
        {
            await Task.Delay(100);
        }

        var output = _outputBuffer.ToString();
        var lines = output.Split(Environment.NewLine);
        
        string bestMove = "";
        string evaluation = "";

        // Parse UCI output for the final score and best move
        foreach (var line in lines)
        {
            if (line.Contains("score cp"))
            {
                // Centipawn extraction logic here
                var parts = line.Split(' ');
                var cpIndex = Array.IndexOf(parts, "cp");
                if (cpIndex != -1 && parts.Length > cpIndex + 1)
                {
                    double score = int.Parse(parts[cpIndex + 1]) / 100.0;
                    evaluation = score > 0 ? $"+{score}" : score.ToString();
                }
            }
            else if (line.Contains("score mate"))
            {
                var parts = line.Split(' ');
                var mateIndex = Array.IndexOf(parts, "mate");
                if (mateIndex != -1 && parts.Length > mateIndex + 1)
                {
                    evaluation = $"Mate in {parts[mateIndex + 1]}";
                }
            }
            
            if (line.StartsWith("bestmove"))
            {
                bestMove = line.Split(' ')[1];
            }
        }

        return (evaluation, bestMove);
    }

    public void Dispose()
    {
        SendCommand("quit");
        _process.WaitForExit(1000);
        _process.Dispose();
    }
}