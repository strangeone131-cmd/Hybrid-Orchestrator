namespace LowLetters;

public class StepCandidateMaker
{
    public int[] Candidate(int x, int y, int goalX, int goalY)
    {
        if (x == goalX && y == goalY) return new int[0];
        return new[] { x + Math.Clamp(goalX - x, -10, 10), y + Math.Clamp(goalY - y, -10, 10) };
    }
}
