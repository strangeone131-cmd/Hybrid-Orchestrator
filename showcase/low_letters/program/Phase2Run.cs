namespace LowLetters
{
    public class Phase2Run
    {
        private int[][] ways = null;
        private int tick = 0;
        private int w0 = 0;
        private int h0 = 0;

        public int[] Step(int w, int h)
        {
            if (ways == null)
            {
                w0 = w;
                h0 = h;

                int[] starts = new StartPositions().Get();
                int[] targets = new TargetMaker().Targets(w, h);
                ways = new WayPlanner().Plan(starts, targets, w, h);

                tick = 0;
            }

            tick = tick + 1;

            int[] result = new int[8];

            for (int i = 0; i < 4; i++)
            {
                int[] way = ways[i];
                int last = way.Length - 1;
                int yi = 2 * tick + 1;

                if (yi <= last)
                {
                    result[i * 2] = way[2 * tick];
                    result[i * 2 + 1] = way[yi];
                }
                else
                {
                    result[i * 2] = way[last - 1];
                    result[i * 2 + 1] = way[last];
                }
            }

            return result;
        }
    }
}
