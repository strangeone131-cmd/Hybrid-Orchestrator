namespace LowLetters;

public class Phase1Step
{
    private static readonly int[] Goal = { 700, 100, 700, 700, 100, 700, 100, 100 };

    public int[] Step(int[] positions)
    {
        var r = new int[8];
        for (int i = 0; i < 8; i++) r[i] = positions[i] + Math.Clamp(Goal[i] - positions[i], -10, 10);
        return r;
    }

    public bool Finished(int[] positions) => positions.SequenceEqual(Goal);
}
