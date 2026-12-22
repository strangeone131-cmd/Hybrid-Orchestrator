namespace LowLetters;

public class StepOptions
{
    public int[] From(int x, int y, int goalX, int goalY)
    {
        var places = new List<int>();
        foreach (int a in Axis(x, goalX))
            foreach (int b in Axis(y, goalY)) { places.Add(a); places.Add(b); }
        return places.ToArray();
    }

    private static List<int> Axis(int p, int goal)
    {
        var l = new List<int> { p, p - 10, p + 10 };
        if (Math.Abs(goal - p) < 10 && goal != p) l.Add(goal);
        return l;
    }
}
