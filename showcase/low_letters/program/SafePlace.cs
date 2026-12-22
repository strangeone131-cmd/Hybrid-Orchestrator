namespace LowLetters
{
    /// <summary>
    /// Says whether one letter may stand at a place at a given tick.
    /// The class keeps nothing between calls: no instance fields, no static fields,
    /// no cache, no counters, and it never changes the ways it is given.
    /// </summary>
    public class SafePlace
    {
        /// <summary>
        /// True when the letter at (x, y) at this tick is inside the window (S.9)
        /// and touches no earlier way at the same tick (S.8).
        /// </summary>
        public bool Safe(int x, int y, int tick, int[][] ways, int w, int h)
        {
            // Step 1: inside the window (S.9).
            int halfW = w / 2;
            int halfH = h / 2;

            if (x < halfW || x > 800 - halfW || y < halfH || y > 800 - halfH)
            {
                return false;
            }

            // Step 2: no touching (S.8), testing every way in the order given.
            if (ways == null)
            {
                return true;
            }

            for (int i = 0; i < ways.Length; i++)
            {
                int[] way = ways[i];

                if (way == null || way.Length == 0)
                {
                    continue;
                }

                int n = way.Length / 2;

                if (n == 0)
                {
                    continue;
                }

                int k = tick;

                if (k < 0)
                {
                    k = 0;
                }

                int ox;
                int oy;

                if (k < n)
                {
                    ox = way[2 * k];
                    oy = way[2 * k + 1];
                }
                else
                {
                    ox = way[2 * (n - 1)];
                    oy = way[2 * (n - 1) + 1];
                }

                long dx = Math.Abs((long)x - (long)ox);
                long dy = Math.Abs((long)y - (long)oy);

                if (dx <= w && dy <= h)
                {
                    return false;
                }
            }

            return true;
        }
    }
}
