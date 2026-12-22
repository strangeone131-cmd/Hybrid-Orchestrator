namespace LowLetters;

public class RunClock
{
    private readonly System.Windows.Forms.Timer timer = new System.Windows.Forms.Timer { Interval = 100 };

    public event EventHandler? Tick;

    public RunClock() { timer.Tick += (s, e) => Tick?.Invoke(this, EventArgs.Empty); }

    public void Start() => timer.Start();

    public void Stop() => timer.Stop();
}
