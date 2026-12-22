namespace LowLetters;

public class RunOrder
{
    private int part;
    private int waited;

    public string Next(bool phase1Finished, bool phase2Finished)
    {
        if (part == 0) { if (!phase1Finished) return "step1"; part = 1; }
        if (part == 1) { if (waited < 50) { waited++; return "wait"; } part = 2; waited = 0; }
        if (part == 2) { if (!phase2Finished) return "step2"; part = 3; }
        if (part == 3) { if (waited < 50) { waited++; return "wait"; } part = 4; return "close"; }
        return "none";
    }
}
