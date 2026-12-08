using CentaurChess;
using System.IO;
using System.Text;

var currentDir = Directory.GetCurrentDirectory();
var stockfishExeName = "stockfish-windows-x86-64-avx2.exe";
var stockfishPath = Path.Combine(Directory.GetParent(currentDir)!.FullName, "stockfish", "stockfish", stockfishExeName);

if (!File.Exists(stockfishPath))
{
    Console.WriteLine($"Error: Stockfish executable not found at {stockfishPath}");
    return;
}

Console.WriteLine("Welcome to Centaur Chess!");
Console.WriteLine("Initializing engine...");

using var orchestrator = new ChessOrchestrator(stockfishPath, "phi4-mini");

while (true)
{
    Console.WriteLine("\nChoose mode:");
    Console.WriteLine("  1. Analyze a single position (FEN)");
    Console.WriteLine("  2. Analyze a full game (PGN)");
    Console.WriteLine("  exit. Quit");
    Console.Write("> ");

    var choice = Console.ReadLine()?.Trim().ToLower();

    if (choice == "exit") break;

    if (choice == "1")
    {
        var defaultFen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";
        Console.WriteLine("\nEnter a FEN string (or press Enter for starting position):");
        Console.Write("> ");
        var input = Console.ReadLine();
        var fen = string.IsNullOrWhiteSpace(input) ? defaultFen : input;
        await orchestrator.AnalyzeAndExplainAsync(fen);
    }
    else if (choice == "2")
    {
        Console.WriteLine("\nPaste your PGN, then press Enter on an empty line:");
        var lines = new StringBuilder();
        string? line;
        while (!string.IsNullOrEmpty(line = Console.ReadLine()))
            lines.AppendLine(line);

        var pgn = lines.ToString().Trim();
        if (string.IsNullOrEmpty(pgn))
        {
            Console.WriteLine("No PGN entered.");
            continue;
        }

        Console.WriteLine("\nAnalyze as which color? (w = White, b = Black, Enter = both):");
        Console.Write("> ");
        var colorInput = Console.ReadLine()?.Trim().ToLower();
        bool? playerIsWhite = colorInput == "w" ? true : colorInput == "b" ? false : null;

        await orchestrator.AnalyzePgnAsync(pgn, playerIsWhite);
    }
}
