namespace LowLetters;

public class WayPlanner
{
    public int[][] Plan(int[] starts, int[] targets, int w, int h)
    {
        var finder = new WayFinder();
        var ways = new List<int[]>();
        for (int i = 0; i < 4; i++)
            ways.Add(finder.Find(starts[2 * i], starts[2 * i + 1], targets[2 * i], targets[2 * i + 1], ways.ToArray(), w, h));
        return ways.ToArray();
    }
}
