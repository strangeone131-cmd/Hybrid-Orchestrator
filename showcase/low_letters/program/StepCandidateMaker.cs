namespace LowLetters
{
    /// <summary>
    /// Computes the place a single letter would be after its one wanted step toward its goal.
    /// Nothing is remembered between calls: every answer comes from the four arguments alone.
    /// </summary>
    public class StepCandidateMaker
    {
        public int[] Candidate(int x, int y, int goalX, int goalY)
        {
            int dx = goalX - x;
            int dy = goalY - y;

            if (dx == 0 && dy == 0)
            {
                return new int[0];
            }

            int stepX;
            if (dx == 0)
            {
                stepX = 0;
            }
            else if (dx > 0)
            {
                stepX = dx >= 10 ? 10 : dx;
            }
            else
            {
                stepX = dx <= -10 ? -10 : dx;
            }

            int stepY;
            if (dy == 0)
            {
                stepY = 0;
            }
            else if (dy > 0)
            {
                stepY = dy >= 10 ? 10 : dy;
            }
            else
            {
                stepY = dy <= -10 ? -10 : dy;
            }

            return new int[] { x + stepX, y + stepY };
        }
    }
}
