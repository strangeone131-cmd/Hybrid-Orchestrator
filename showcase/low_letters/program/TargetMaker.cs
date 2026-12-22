namespace LowLetters
{
    /// <summary>
    /// Computes the four phase-2 target centres of C4.3 for a block whose middle is
    /// exactly (400,400) and whose neighbouring boxes have exactly 10 pixels between them.
    /// </summary>
    public class TargetMaker
    {
        /// <summary>
        /// Returns the eight numbers A x, A y, B x, B y, C x, C y, D x, D y for the given
        /// common box width w and common box height h, in pixels.
        /// </summary>
        public int[] Targets(int w, int h)
        {
            int halfW = w / 2;
            int halfH = h / 2;

            int[] t = new int[8];

            t[0] = 395 - halfW;
            t[1] = 395 - halfH;
            t[2] = 405 + halfW;
            t[3] = 395 - halfH;
            t[4] = 405 + halfW;
            t[5] = 405 + halfH;
            t[6] = 395 - halfW;
            t[7] = 405 + halfH;

            return t;
        }
    }
}
