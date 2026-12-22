namespace LowLetters
{
    public class Phase2Finish
    {
        public bool Finished(int[] positions, int[] targets)
        {
            if (positions == null)
            {
                return false;
            }

            if (targets == null)
            {
                return false;
            }

            if (positions.Length < 8)
            {
                return false;
            }

            if (targets.Length < 8)
            {
                return false;
            }

            for (int i = 0; i < 8; i++)
            {
                if (positions[i] != targets[i])
                {
                    return false;
                }
            }

            return true;
        }
    }
}
