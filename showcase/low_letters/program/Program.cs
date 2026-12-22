using System;
using System.Drawing;
using System.Windows.Forms;

namespace LowLetters
{
    public static class Program
    {
        [STAThread]
        public static void Main()
        {
            var window = new MainWindow();
            var boxSize = new BoxSize();
            var drawer = new LetterDrawer();
            var clock = new RunClock();
            var order = new RunOrder();
            var phase1Step = new Phase1Step();
            var phase1Guard = new Phase1Guard();
            var startPositions = new StartPositions();
            var targetMaker = new TargetMaker();
            var phase2Run = new Phase2Run();
            var phase2Finish = new Phase2Finish();

            int[] size = boxSize.Measure();
            int w = size[0];
            int h = size[1];

            int[] positions = new int[] { 100, 100, 700, 100, 700, 700, 100, 700 };
            int[] targets = targetMaker.Targets(w, h);
            bool inPhase2 = false;

            window.Paint += (sender, e) =>
                drawer.Draw(e.Graphics, positions, boxSize.LetterFont(), w, h);

            window.Shown += (sender, e) => clock.Start();

            window.FormClosed += (sender, e) => clock.Stop();

            clock.Tick += (sender, e) =>
            {
                string action = order.Next(
                    phase1Step.Finished(positions),
                    inPhase2 && phase2Finish.Finished(positions, targets));

                switch (action)
                {
                    case "step1":
                        positions = phase1Step.Step(positions);
                        if (!phase1Guard.Holds(positions, w, h))
                        {
                            clock.Stop();
                            throw new InvalidOperationException("Phase 1 guard does not hold.");
                        }
                        window.Invalidate();
                        break;

                    case "step2":
                        if (!inPhase2)
                        {
                            inPhase2 = true;
                            positions = startPositions.Get();
                        }
                        positions = phase2Run.Step(w, h);
                        window.Invalidate();
                        break;

                    case "close":
                        clock.Stop();
                        window.Close();
                        break;

                    case "wait":
                    case "none":
                        break;
                }
            };

            Application.Run(window);
        }
    }
}
