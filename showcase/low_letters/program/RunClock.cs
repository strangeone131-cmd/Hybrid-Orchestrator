namespace LowLetters
{
    public class RunClock
    {
        private readonly System.Windows.Forms.Timer timer;
        private bool running;

        public event EventHandler? Tick;

        public RunClock()
        {
            timer = new System.Windows.Forms.Timer();
            timer.Interval = 100;
            timer.Enabled = false;
            timer.Tick += OnTimerTick;
            running = false;
        }

        public void Start()
        {
            if (running)
            {
                return;
            }

            running = true;
            timer.Start();
        }

        public void Stop()
        {
            if (!running)
            {
                return;
            }

            running = false;
            timer.Stop();
        }

        private void OnTimerTick(object? sender, EventArgs e)
        {
            Tick?.Invoke(this, EventArgs.Empty);
        }
    }
}
