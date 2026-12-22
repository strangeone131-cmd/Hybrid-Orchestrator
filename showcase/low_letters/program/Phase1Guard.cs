namespace LowLetters
{
    /// <summary>
    /// Checks S.8 (no touching) and S.9 (inside the window) for the four letters A, B, C and D.
    /// </summary>
    public class Phase1Guard
    {
        public bool Holds(int[] positions, int w, int h)
        {
            if (positions == null)
            {
                return false;
            }

            if (positions.Length != 8)
            {
                return false;
            }

            long ax = (long)positions[0];
            long ay = (long)positions[1];
            long bx = (long)positions[2];
            long by = (long)positions[3];
            long cx = (long)positions[4];
            long cy = (long)positions[5];
            long dx = (long)positions[6];
            long dy = (long)positions[7];
            long W = (long)w;
            long H = (long)h;

            // Step 2 (S.9): every letter's box must lie inside the 800 x 800 drawing area.
            if (2 * ax < W || 2 * ax > 1600 - W || 2 * ay < H || 2 * ay > 1600 - H)
            {
                return false;
            }

            if (2 * bx < W || 2 * bx > 1600 - W || 2 * by < H || 2 * by > 1600 - H)
            {
                return false;
            }

            if (2 * cx < W || 2 * cx > 1600 - W || 2 * cy < H || 2 * cy > 1600 - H)
            {
                return false;
            }

            if (2 * dx < W || 2 * dx > 1600 - W || 2 * dy < H || 2 * dy > 1600 - H)
            {
                return false;
            }

            // Step 3 (S.8): every pair of different letters must be apart.
            if (!Apart(ax, ay, bx, by, W, H) ||
                !Apart(ax, ay, cx, cy, W, H) ||
                !Apart(ax, ay, dx, dy, W, H) ||
                !Apart(bx, by, cx, cy, W, H) ||
                !Apart(bx, by, dx, dy, W, H) ||
                !Apart(cx, cy, dx, dy, W, H))
            {
                return false;
            }

            return true;
        }

        private static bool Apart(long px, long py, long qx, long qy, long w, long h)
        {
            long ddx = px - qx;
            if (ddx < 0)
            {
                ddx = -ddx;
            }

            long ddy = py - qy;
            if (ddy < 0)
            {
                ddy = -ddy;
            }

            return ddx > w || ddy > h;
        }
    }
}
