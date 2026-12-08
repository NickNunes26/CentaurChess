using Chess;
using System.Globalization;
using System.Text.RegularExpressions;

namespace CentaurChess;

public enum MoveKind
{
    Normal,
    Good,
    Inaccuracy,
    Mistake,
    Blunder,
    Brilliant,      // depth-23 reveals the move is much stronger than depth-12 suggested
    HiddenBlunder   // depth-23 reveals the move is much weaker than depth-12 suggested
}

public record MoveEvaluation(
    int MoveNumber,
    bool IsWhite,
    string MoveSan,
    string FenBefore,
    string FenAfter,
    double EvalBefore,       // deep (D23) eval of position before the move
    double EvalAfter,        // deep (D23) eval of position after the move
    double ShallowEvalAfter) // D12 eval of position after the move
{
    // How much the eval shifted (using the accurate D23 values)
    public double Swing => Math.Abs(EvalAfter - EvalBefore);

    // How much the D23 eval differs from D12 for this position.
    // Positive  = D23 is more favorable for White than D12 thought.
    // Negative  = D23 is less favorable for White than D12 thought.
    public double DepthDelta => EvalAfter - ShallowEvalAfter;

    public MoveKind Classify(bool isWhite)
    {
        // Was the move good for the player who made it?
        bool deepFavorable = isWhite ? EvalAfter > EvalBefore : EvalAfter < EvalBefore;

        // Does depth reveal something the shallow search missed, in the player's favor?
        bool depthFavorable = isWhite ? DepthDelta > 0 : DepthDelta < 0;

        if (Math.Abs(DepthDelta) >= 0.5 && depthFavorable)  return MoveKind.Brilliant;
        if (Math.Abs(DepthDelta) >= 0.5 && !depthFavorable) return MoveKind.HiddenBlunder;
        if (Swing >= 2.0 && !deepFavorable) return MoveKind.Blunder;
        if (Swing >= 1.0 && !deepFavorable) return MoveKind.Mistake;
        if (Swing >= 0.5 && !deepFavorable) return MoveKind.Inaccuracy;
        if (Swing >= 0.5 && deepFavorable)  return MoveKind.Good;
        return MoveKind.Normal;
    }
}

public class PgnAnalyzer(StockfishEngine engine)
{
    public async Task<List<MoveEvaluation>> AnalyzeAsync(string pgn, int depth = 23)
    {
        var loadedBoard = ChessBoard.LoadFromPgn(pgn);
        var gameHistory = loadedBoard.ExecutedMoves;
        var sanMoves = ExtractSanMoves(pgn);

        var replayBoard = new ChessBoard();
        var results = new List<MoveEvaluation>(gameHistory.Count);

        int count = Math.Min(gameHistory.Count, sanMoves.Count);
        char[] spin = ['|', '/', '-', '\\'];
        int spinIdx = 0;

        // Helper: builds the progress callback for a given move label
        Action<int> MakeProgress(string label) => d =>
            Console.Write($"\r  {label}  {spin[spinIdx++ % spin.Length]}  depth {d}/{depth}   ");

        var initResult = await engine.AnalyzePositionAsync(replayBoard.ToFen(), depth,
            MakeProgress($"Starting position (0/{count})"));
        double prevEval = ParseEval(initResult.DeepEval);

        for (int i = 0; i < count; i++)
        {
            var fenBefore = replayBoard.ToFen();
            replayBoard.Move(gameHistory[i]);
            var fenAfter = replayBoard.ToFen();

            var result = await engine.AnalyzePositionAsync(fenAfter, depth,
                MakeProgress($"Move {i + 1}/{count} ({sanMoves[i]})"));

            double curEval    = ParseEval(result.DeepEval);
            double curShallow = string.IsNullOrEmpty(result.ShallowEval)
                ? curEval : ParseEval(result.ShallowEval);

            // UCI scores are always from the side-to-move's perspective.
            // Normalize to white's perspective so all evals are on the same scale.
            // After white's move (even i) it is black's turn → negate.
            // After black's move (odd i) it is white's turn → keep as is.
            if (i % 2 == 0) { curEval = -curEval; curShallow = -curShallow; }

            results.Add(new MoveEvaluation(
                MoveNumber: i / 2 + 1,
                IsWhite: i % 2 == 0,
                MoveSan: sanMoves[i],
                FenBefore: fenBefore,
                FenAfter: fenAfter,
                EvalBefore: prevEval,
                EvalAfter: curEval,
                ShallowEvalAfter: curShallow));

            prevEval = curEval;
        }

        Console.WriteLine();
        return results;
    }

    private static List<string> ExtractSanMoves(string pgn)
    {
        var body = Regex.Replace(pgn, @"\[.*?\]", "", RegexOptions.Singleline);
        body = Regex.Replace(body, @"\{[^}]*\}", "");
        body = Regex.Replace(body, @"\([^)]*\)", "");
        body = Regex.Replace(body, @"\d+\.+\s*", "");
        body = Regex.Replace(body, @"(1-0|0-1|1/2-1/2|\*)", "");
        return [.. body.Split((char[])[' ', '\n', '\r', '\t'], StringSplitOptions.RemoveEmptyEntries)];
    }

    public static double ParseEval(string eval)
    {
        if (string.IsNullOrEmpty(eval)) return 0;
        if (eval.StartsWith("Mate in "))
            return int.Parse(eval["Mate in ".Length..]) > 0 ? 100.0 : -100.0;
        return double.TryParse(eval.TrimStart('+'),
            NumberStyles.Any, CultureInfo.InvariantCulture, out var v) ? v : 0;
    }
}
