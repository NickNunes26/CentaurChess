using System.Diagnostics;
using System.Globalization;
using System.Text;

namespace CentaurChess;

public record EngineResult(string ShallowEval, string DeepEval, string BestMove);

public class StockfishEngine : IDisposable
{
    private readonly Process _process;
    private readonly StringBuilder _outputBuffer = new();
    private readonly object _bufferLock = new();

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
                lock (_bufferLock)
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

    public async Task<EngineResult> AnalyzePositionAsync(string fen, int depth = 23, Action<int>? onDepth = null)
    {
        lock (_bufferLock)
            _outputBuffer.Clear();
        SendCommand($"position fen {fen}");
        SendCommand($"go depth {depth}");

        while (true)
        {
            string snapshot;
            bool done;
            lock (_bufferLock)
            {
                snapshot = _outputBuffer.ToString();
                done = snapshot.Contains("bestmove");
            }
            if (done) break;

            onDepth?.Invoke(ExtractCurrentDepth(snapshot));
            await Task.Delay(100);
        }

        string output;
        lock (_bufferLock)
            output = _outputBuffer.ToString();

        string bestMove = "";
        string shallowEval = "";
        string deepEval = "";
        int shallowDepthReached = 0;

        foreach (var line in output.Split(Environment.NewLine))
        {
            // Skip aspiration-window bounds — not exact scores
            if (line.Contains("lowerbound") || line.Contains("upperbound")) continue;

            if (line.StartsWith("info") && line.Contains("score"))
            {
                var parts = line.Split(' ');
                var depthIdx = Array.IndexOf(parts, "depth");
                if (depthIdx == -1 || !int.TryParse(parts[depthIdx + 1], out int d)) continue;

                var score = ParseScoreFromParts(parts);
                if (score is null) continue;

                // Capture the deepest depth-≤12 result as the "shallow" eval
                if (d <= 18 && d > shallowDepthReached)
                {
                    shallowEval = score;
                    shallowDepthReached = d;
                }

                // Always overwrite — ends up being the final (deepest) eval
                deepEval = score;
            }

            if (line.StartsWith("bestmove"))
                bestMove = line.Split(' ')[1];
        }

        // Fallback: if depth 12 was never reached (very fast mate etc.) use deep eval
        if (string.IsNullOrEmpty(shallowEval))
            shallowEval = deepEval;

        return new EngineResult(shallowEval, deepEval, bestMove);
    }

    private static int ExtractCurrentDepth(string output)
    {
        int max = 0;
        foreach (var line in output.Split('\n'))
        {
            if (!line.StartsWith("info")) continue;
            var parts = line.Split(' ');
            var idx = Array.IndexOf(parts, "depth");
            if (idx != -1 && int.TryParse(parts[idx + 1], out int d))
                max = Math.Max(max, d);
        }
        return max;
    }

    private static string? ParseScoreFromParts(string[] parts)
    {
        var cpIdx = Array.IndexOf(parts, "cp");
        if (cpIdx != -1 && parts.Length > cpIdx + 1 &&
            int.TryParse(parts[cpIdx + 1], out int cp))
        {
            double score = cp / 100.0;
            return score > 0
                ? $"+{score.ToString("F2", CultureInfo.InvariantCulture)}"
                : score.ToString("F2", CultureInfo.InvariantCulture);
        }

        var mateIdx = Array.IndexOf(parts, "mate");
        if (mateIdx != -1 && parts.Length > mateIdx + 1 &&
            int.TryParse(parts[mateIdx + 1], out int mate))
            return $"Mate in {mate}";

        return null;
    }

    public void Dispose()
    {
        SendCommand("quit");
        _process.WaitForExit(1000);
        _process.Dispose();
    }
}
