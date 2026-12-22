namespace LowLetters
{
    public class RunOrder
    {
        private int stage;
        private int waitTicksLeft;

        public RunOrder()
        {
            stage = 1;
            waitTicksLeft = 0;
        }

        public string Next(bool phase1Finished, bool phase2Finished)
        {
            if (stage == 1)
            {
                if (phase1Finished)
                {
                    stage = 2;
                    waitTicksLeft = 50;
                }
                else
                {
                    return "step1";
                }
            }

            if (stage == 2)
            {
                if (waitTicksLeft > 0)
                {
                    waitTicksLeft = waitTicksLeft - 1;
                    return "wait";
                }

                stage = 3;
                return "step2";
            }

            if (stage == 3)
            {
                if (phase2Finished)
                {
                    stage = 4;
                    waitTicksLeft = 50;
                }
                else
                {
                    return "step2";
                }
            }

            if (stage == 4)
            {
                if (waitTicksLeft > 0)
                {
                    waitTicksLeft = waitTicksLeft - 1;
                    return "wait";
                }

                stage = 5;
                return "close";
            }

            return "none";
        }
    }
}
