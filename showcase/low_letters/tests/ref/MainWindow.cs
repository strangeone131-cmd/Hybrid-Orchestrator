using System.Drawing;
using System.Windows.Forms;

namespace LowLetters;

public class MainWindow: Form
{
    public MainWindow()
    {
        Text = "Letters";
        AutoScaleMode = AutoScaleMode.None;
        FormBorderStyle = FormBorderStyle.FixedSingle;
        MaximizeBox = false;
        StartPosition = FormStartPosition.CenterScreen;
        BackColor = Color.Black;
        DoubleBuffered = true;
        ClientSize = new Size(800, 800);
    }
}
