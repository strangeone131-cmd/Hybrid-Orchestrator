namespace LowLetters;

public class SafePlace
{
    public bool Safe(int x, int y, int tick, int[][] ways, int w, int h)
    {
        if (x < w / 2 || x > 800 - w / 2 || y < h / 2 || y > 800 - h / 2) return false;
        foreach (int[] way in ways)
        {
            int k = Math.Min(tick, way.Length / 2 - 1);
            if (Math.Abs(x - way[2 * k]) <= w && Math.Abs(y - way[2 * k + 1]) <= h) return false;
        }
        return true;
    }
}
