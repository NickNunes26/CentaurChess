using System.Text;
using System.Text.Json;

namespace CentaurChess;

public class OllamaClient
{
    private readonly HttpClient _httpClient = new();
    private readonly string _model;

    public OllamaClient(string model = "phi4-mini")
    {
        _model = model;
        _httpClient.BaseAddress = new Uri("http://localhost:11434");
        _httpClient.Timeout = TimeSpan.FromMinutes(5);
    }

    public async Task<string> GetExplanationAsync(string fen, string evaluation, string bestMove)
    {
        var prompt =
            $"You are a grandmaster chess coach. The board is at FEN '{fen}'. " +
            $"Stockfish evaluates it as {evaluation} and recommends {bestMove}. " +
            $"In 2-3 sentences explain why this is the best move strategically. " +
            $"Then add 2-3 short bullet-point tips on what to watch for in this type of position.";
        return await CallOllamaAsync(prompt);
    }

    public async Task<string> GetMoveAnalysisAsync(
        string fenBefore, string moveSan, int moveNumber, bool isWhite,
        double evalBefore, double evalAfter, double depthDelta, MoveKind kind)
    {
        var side  = isWhite ? "White" : "Black";
        var swing = Math.Abs(evalAfter - evalBefore);

        // Build a context note based on the move classification
        var kindNote = kind switch
        {
            MoveKind.Brilliant =>
                $"Notably, at shallow (depth-12) analysis this move looks ordinary, " +
                $"but at depth-23 it reveals itself to be {depthDelta:+0.00;-0.00} pawns stronger — a sign of genuine depth and hidden resources.",
            MoveKind.HiddenBlunder =>
                $"Critically, at shallow (depth-12) analysis this move appeared acceptable, " +
                $"but at depth-23 it turns out to be {Math.Abs(depthDelta):F2} pawns weaker than expected — a hidden blunder only deep calculation exposes.",
            MoveKind.Blunder  => "This was a serious blunder that dramatically damaged the position.",
            MoveKind.Mistake  => "This was a significant mistake that gave away meaningful advantage.",
            MoveKind.Good     => "This was a strong move that improved the position noticeably.",
            _                 => ""
        };

        var prompt =
            $"You are a grandmaster chess coach reviewing a game. " +
            $"On move {moveNumber}, {side} played {moveSan}. " +
            $"The position before (FEN: '{fenBefore}') had evaluation {evalBefore:+0.00;-0.00}. " +
            $"After the move the evaluation became {evalAfter:+0.00;-0.00} — a swing of {swing:F2} pawns. " +
            (kindNote.Length > 0 ? kindNote + " " : "") +
            $"\n\nProvide two sections:" +
            $"\n1. EXPLANATION (2-3 sentences): Why was this move so impactful? What tactical or strategic idea does it hinge on?" +
            $"\n2. TIPS (2-3 bullet points): Practical advice for the player in similar positions — " +
            $"what patterns or threats to look for, what looks scary but isn't a real threat, " +
            $"what piece coordination or pawn structure ideas to keep in mind.";

        return await CallOllamaAsync(prompt);
    }

    private async Task<string> CallOllamaAsync(string prompt)
    {
        var requestBody = new { model = _model, prompt, stream = false };
        var content = new StringContent(JsonSerializer.Serialize(requestBody), Encoding.UTF8, "application/json");

        try
        {
            var response = await _httpClient.PostAsync("/api/generate", content);
            response.EnsureSuccessStatusCode();
            var responseString = await response.Content.ReadAsStringAsync();
            using var jsonDoc = JsonDocument.Parse(responseString);
            return jsonDoc.RootElement.GetProperty("response").GetString() ?? "No explanation generated.";
        }
        catch (Exception ex)
        {
            return $"Error connecting to Ollama: {ex.Message}. Make sure Ollama is running and the model '{_model}' is pulled.";
        }
    }
}
