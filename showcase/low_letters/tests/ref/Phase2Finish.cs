namespace LowLetters;

public class Phase2Finish
{
    public bool Finished(int[] positions, int[] targets) => positions.SequenceEqual(targets);
}
