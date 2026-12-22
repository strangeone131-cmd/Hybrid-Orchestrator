namespace LowLetters
{
    /// <summary>
    /// Works out, for one letter, every place it may be after a single step (S.6 only).
    /// </summary>
    public class StepOptions
    {
        /// <summary>
        /// Returns every place the letter at (x, y) may be at after one step towards
        /// (goalX, goalY), as pairs x, y one after another in one new int[].
        /// </summary>
        public int[] From(int x, int y, int goalX, int goalY)
        {
            int[] xDeltas = Deltas(goalX - x);
            int[] yDeltas = Deltas(goalY - y);

            int[] result = new int[xDeltas.Length * yDeltas.Length * 2];

            int index = 0;
            for (int i = 0; i < xDeltas.Length; i++)
            {
                int px = x + xDeltas[i];
                for (int j = 0; j < yDeltas.Length; j++)
                {
                    result[index++] = px;
                    result[index++] = y + yDeltas[j];
                }
            }

            return result;
        }

        private static int[] Deltas(int difference)
        {
            List<int> list = new List<int>(4);
            list.Add(-10);
            list.Add(0);
            list.Add(10);

            if (difference != 0 && difference > -10 && difference < 10)
            {
                list.Add(difference);
            }

            list.Sort();
            return list.ToArray();
        }
    }
}
