namespace LowLetters
{
    public class WayPlanner
    {
        public int[][] Plan(int[] starts, int[] targets, int w, int h)
        {
            if (starts == null || starts.Length != 8)
            {
                throw new ArgumentException("starts must have 8 numbers");
            }

            if (targets == null || targets.Length != 8)
            {
                throw new ArgumentException("targets must have 8 numbers");
            }

            string[] names = { "A", "B", "C", "D" };
            int[][] planned = new int[0][];
            int[][] ways = new int[4][];

            for (int i = 0; i < 4; i++)
            {
                int[] way = new WayFinder().Find(
                    starts[2 * i],
                    starts[2 * i + 1],
                    targets[2 * i],
                    targets[2 * i + 1],
                    planned,
                    w,
                    h);

                if (way == null || way.Length == 0)
                {
                    throw new InvalidOperationException("no way for letter " + names[i]);
                }

                ways[i] = way;

                int[][] next = new int[planned.Length + 1][];
                for (int k = 0; k < planned.Length; k++)
                {
                    next[k] = planned[k];
                }
                next[planned.Length] = way;
                planned = next;
            }

            return ways;
        }
    }
}
