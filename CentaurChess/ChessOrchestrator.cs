namespace CentaurChess;

public class ChessOrchestrator : IDisposable
{
    private readonly StockfishEngine _engine;
    private readonly OllamaClient _llmClient;

    public ChessOrchestrator(string stockfishPath, string ollamaModel = "phi4-mini")
    {
        _engine = new StockfishEngine(stockfishPath);
        _llmClient = new OllamaClient(ollamaModel);
    }

    public async Task AnalyzeAndExplainAsync(string fen, int depth = 23)
    {
        Console.WriteLine($"\n[1/3] Analyzing position with Stockfish (depth {depth})...");

        var result = await _engine.AnalyzePositionAsync(fen, depth);

        Console.WriteLine($"\n[2/3] Engine Results:");
        Console.WriteLine($"  Shallow eval (depth 12): {result.ShallowEval}");
        Console.WriteLine($"  Deep eval    (depth {depth}): {result.DeepEval}");
        Console.WriteLine($"  Best move:   {result.BestMove}");

        Console.WriteLine($"\n[3/3] Generating explanation via local LLM...");
        var explanation = await _llmClient.GetExplanationAsync(fen, result.DeepEval, result.BestMove);

        Console.WriteLine("\n[Analysis complete]");
        Console.WriteLine(new string('-', 50));
        Console.WriteLine(explanation);
        Console.WriteLine(new string('-', 50));
    }

    public async Task AnalyzePgnAsync(string pgn, bool? playerIsWhite = null, int topN = 3, int depth = 23)
    {
        var analyzer = new PgnAnalyzer(_engine);

        Console.WriteLine($"\n[1/3] Evaluating all positions (depth {depth})...");
        var moves = await analyzer.AnalyzeAsync(pgn, depth);

        if (moves.Count == 0)
        {
            Console.WriteLine("No moves found in PGN.");
            return;
        }

        var filtered = playerIsWhite.HasValue
            ? moves.Where(m => m.IsWhite == playerIsWhite.Value).ToList()
            : moves;

        // Rank by the larger of: eval swing or depth-discovery delta.
        // This surfaces both high-swing moves and brilliant/hidden-blunder discoveries.
        var topMoves = filtered
            .OrderByDescending(m => Math.Max(m.Swing, Math.Abs(m.DepthDelta)))
            .Take(topN)
            .OrderBy(m => m.MoveNumber).ThenBy(m => m.IsWhite ? 0 : 1)
            .ToList();

        Console.WriteLine($"\n[2/3] Top {topN} turning points:");
        foreach (var m in topMoves)
        {
            var side = m.IsWhite ? "White" : "Black";
            var dot  = m.IsWhite ? "." : "...";
            var kind = m.Classify(playerIsWhite ?? m.IsWhite);
            Console.WriteLine(
                $"  Move {m.MoveNumber}{dot} {m.MoveSan} ({side})  |  " +
                $"{FormatEval(m.EvalBefore)} → {FormatEval(m.EvalAfter)}  |  " +
                $"swing: {m.Swing:F2}  |  depth delta: {m.DepthDelta:+0.00;-0.00}  |  " +
                $"[{KindLabel(kind)}]");
        }

        Console.WriteLine($"\n[3/3] Generating explanations via local LLM...");
        foreach (var m in topMoves)
        {
            var dot  = m.IsWhite ? "." : "...";
            var kind = m.Classify(playerIsWhite ?? m.IsWhite);
            Console.WriteLine($"\n--- Move {m.MoveNumber}{dot} {m.MoveSan}  [{KindLabel(kind)}] ---");
            var explanation = await _llmClient.GetMoveAnalysisAsync(
                m.FenBefore, m.MoveSan, m.MoveNumber, m.IsWhite,
                m.EvalBefore, m.EvalAfter, m.DepthDelta, kind);
            Console.WriteLine(explanation);
            Console.WriteLine(new string('-', 50));
        }
    }

    private static string FormatEval(double v) =>
        Math.Abs(v) >= 99 ? (v > 0 ? "+M" : "-M") :
        v >= 0 ? $"+{v:F2}" : $"{v:F2}";

    private static string KindLabel(MoveKind k) => k switch
    {
        MoveKind.Brilliant     => "Brilliant !!",
        MoveKind.HiddenBlunder => "Hidden Blunder ??",
        MoveKind.Blunder       => "Blunder ??",
        MoveKind.Mistake       => "Mistake ?",
        MoveKind.Inaccuracy    => "Inaccuracy ?!",
        MoveKind.Good          => "Good !",
        _                      => "Normal"
    };

    public void Dispose() => _engine.Dispose();
}
