namespace LowLetters;

public class WayFinder
{
    private readonly SafePlace safe = new SafePlace();
    private readonly StepOptions options = new StepOptions();
    private readonly StepCandidateMaker wanted = new StepCandidateMaker();

    public int[] Find(int startX, int startY, int goalX, int goalY, int[][] ways, int w, int h)
    {
        int last = 0;
        foreach (int[] way in ways) last = Math.Max(last, way.Length / 2 - 1);
        for (int ticks = Need(startX, startY, goalX, goalY); ticks <= 1000; ticks++)
        {
            bool free = true;
            for (int t = ticks; t <= last; t++) free &= safe.Safe(goalX, goalY, t, ways, w, h);
            if (!free) continue;
            int[]? way = Try(startX, startY, goalX, goalY, ways, w, h, ticks);
            if (way != null) return way;
        }
        return new int[0];
    }

    private static int Need(int x, int y, int goalX, int goalY) =>
        (Math.Max(Math.Abs(goalX - x), Math.Abs(goalY - y)) + 9) / 10;

    // A step away from the goal on an axis is the last resort, so it weighs more than any number of detours.
    private static int Away(int from, int to, int goal) => Math.Abs(goal - to) > Math.Abs(goal - from) ? 10000 : 0;

    // All places reachable tick by tick, each with the lowest cost so far and where it came from.
    private int[]? Try(int startX, int startY, int goalX, int goalY, int[][] ways, int w, int h, int ticks)
    {
        var layers = new List<Dictionary<(int x, int y), (int cost, int px, int py)>>
            { new() { [(startX, startY)] = (0, startX, startY) } };
        for (int t = 1; t <= ticks; t++)
        {
            var next = new Dictionary<(int x, int y), (int cost, int px, int py)>();
            foreach (var (from, info) in layers[t - 1])
            {
                int[] want = wanted.Candidate(from.x, from.y, goalX, goalY);
                if (want.Length == 0) want = new[] { from.x, from.y };
                int[] to = options.From(from.x, from.y, goalX, goalY);
                for (int i = 0; i < to.Length; i += 2)
                {
                    int x = to[i], y = to[i + 1];
                    if (Need(x, y, goalX, goalY) > ticks - t) continue;
                    int cost = info.cost + (x == want[0] && y == want[1] ? 0 : 1)
                               + Away(from.x, x, goalX) + Away(from.y, y, goalY);
                    bool known = next.TryGetValue((x, y), out var old);
                    if (known && old.cost <= cost) continue;
                    if (known || safe.Safe(x, y, t, ways, w, h)) next[(x, y)] = (cost, from.x, from.y);
                }
            }
            layers.Add(next);
        }
        if (!layers[ticks].ContainsKey((goalX, goalY))) return null;
        var way = new int[2 * (ticks + 1)];
        (int x, int y) at = (goalX, goalY);
        for (int t = ticks; t >= 0; t--)
        {
            way[2 * t] = at.x;
            way[2 * t + 1] = at.y;
            var info = layers[t][at];
            at = (info.px, info.py);
        }
        return way;
    }
}
