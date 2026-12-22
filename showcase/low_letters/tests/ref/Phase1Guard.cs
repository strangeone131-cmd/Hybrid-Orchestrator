namespace LowLetters;

public class Phase1Guard
{
    public bool Holds(int[] positions, int w, int h)
    {
        for (int i = 0; i < 4; i++)
        {
            int x = positions[2 * i], y = positions[2 * i + 1];
            if (x < w / 2 || x > 800 - w / 2 || y < h / 2 || y > 800 - h / 2) return false;
            for (int j = 0; j < i; j++)
                if (Math.Abs(x - positions[2 * j]) <= w && Math.Abs(y - positions[2 * j + 1]) <= h) return false;
        }
        return true;
    }
}
