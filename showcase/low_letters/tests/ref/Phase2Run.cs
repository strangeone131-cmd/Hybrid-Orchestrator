namespace LowLetters;

public class Phase2Run
{
    private int[][]? ways;
    private int tick;

    public int[] Step(int w, int h)
    {
        ways ??= new WayPlanner().Plan(new StartPositions().Get(), new TargetMaker().Targets(w, h), w, h);
        tick++;
        var places = new int[8];
        for (int i = 0; i < 4; i++)
        {
            int k = Math.Min(tick, ways[i].Length / 2 - 1);
            places[2 * i] = ways[i][2 * k];
            places[2 * i + 1] = ways[i][2 * k + 1];
        }
        return places;
    }
}
