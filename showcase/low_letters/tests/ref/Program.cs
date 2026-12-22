using System.Windows.Forms;

namespace LowLetters;

public static class Program
{
    [STAThread]
    public static void Main()
    {
        var window = new MainWindow();
        var box = new BoxSize();
        int[] size = box.Measure();
        int w = size[0], h = size[1];
        int[] positions = { 100, 100, 700, 100, 700, 700, 100, 700 };
        int[] targets = new TargetMaker().Targets(w, h);
        var drawer = new LetterDrawer();
        var order = new RunOrder();
        var clock = new RunClock();
        var phase1 = new Phase1Step();
        var guard = new Phase1Guard();
        var phase2 = new Phase2Run();
        var finish = new Phase2Finish();
        bool inPhase2 = false;
        window.Paint += (s, e) => drawer.Draw(e.Graphics, positions, box.LetterFont(), w, h);
        clock.Tick += (s, e) =>
        {
            switch (order.Next(phase1.Finished(positions), inPhase2 && finish.Finished(positions, targets)))
            {
                case "step1":
                    positions = phase1.Step(positions);
                    if (!guard.Holds(positions, w, h)) { clock.Stop(); throw new InvalidOperationException("letters touch or are outside"); }
                    window.Invalidate();
                    break;
                case "step2":
                    if (!inPhase2) { inPhase2 = true; positions = new StartPositions().Get(); }
                    positions = phase2.Step(w, h);
                    window.Invalidate();
                    break;
                case "close":
                    clock.Stop();
                    window.Close();
                    break;
            }
        };
        window.Shown += (s, e) => clock.Start();
        window.FormClosed += (s, e) => clock.Stop();
        Application.Run(window);
    }
}
