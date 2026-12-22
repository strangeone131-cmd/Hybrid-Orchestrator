namespace LowLetters
{
    /// <summary>
    /// Moves the four letters of phase 1 toward their clockwise targets and reports
    /// when phase 1 is finished. The class keeps no state between calls.
    /// </summary>
    public class Phase1Step
    {
        // Fixed phase-1 targets: A -> (700,100), B -> (700,700), C -> (100,700), D -> (100,100).
        private const int ATargetX = 700;
        private const int ATargetY = 100;
        private const int BTargetX = 700;
        private const int BTargetY = 700;
        private const int CTargetX = 100;
        private const int CTargetY = 700;
        private const int DTargetX = 100;
        private const int DTargetY = 100;

        private const int StepSize = 10;

        /// <summary>
        /// Returns a new array of 8 numbers holding the places after one step,
        /// in the order A's x, A's y, B's x, B's y, C's x, C's y, D's x, D's y.
        /// The array handed in is never changed.
        /// </summary>
        public int[] Step(int[] positions)
        {
            if (positions == null)
            {
                throw new ArgumentException("positions must not be null.", "positions");
            }

            if (positions.Length != 8)
            {
                throw new ArgumentException("positions must have exactly 8 numbers.", "positions");
            }

            int[] result = new int[8];

            result[0] = MoveOneAxis(positions[0], ATargetX);
            result[1] = MoveOneAxis(positions[1], ATargetY);

            result[2] = MoveOneAxis(positions[2], BTargetX);
            result[3] = MoveOneAxis(positions[3], BTargetY);

            result[4] = MoveOneAxis(positions[4], CTargetX);
            result[5] = MoveOneAxis(positions[5], CTargetY);

            result[6] = MoveOneAxis(positions[6], DTargetX);
            result[7] = MoveOneAxis(positions[7], DTargetY);

            return result;
        }

        /// <summary>
        /// True only when all four letters are exactly on their targets at the same time.
        /// </summary>
        public bool Finished(int[] positions)
        {
            if (positions == null)
            {
                throw new ArgumentException("positions must not be null.", "positions");
            }

            if (positions.Length != 8)
            {
                throw new ArgumentException("positions must have exactly 8 numbers.", "positions");
            }

            return positions[0] == ATargetX
                && positions[1] == ATargetY
                && positions[2] == BTargetX
                && positions[3] == BTargetY
                && positions[4] == CTargetX
                && positions[5] == CTargetY
                && positions[6] == DTargetX
                && positions[7] == DTargetY;
        }

        /// <summary>
        /// Moves one coordinate 10 pixels toward its target, clamped so it never passes the target.
        /// </summary>
        private static int MoveOneAxis(int current, int target)
        {
            if (current < target)
            {
                int next = current + StepSize;
                if (next > target)
                {
                    next = target;
                }

                return next;
            }

            if (current > target)
            {
                int next = current - StepSize;
                if (next < target)
                {
                    next = target;
                }

                return next;
            }

            return target;
        }
    }
}
