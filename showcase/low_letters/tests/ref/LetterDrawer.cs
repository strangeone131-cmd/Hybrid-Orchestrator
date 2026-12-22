using System.Drawing;

namespace LowLetters;

public class LetterDrawer
{
    public void Draw(Graphics g, int[] positions, Font font, int w, int h)
    {
        g.Clear(Color.Black);
        using var format = new StringFormat(StringFormatFlags.NoWrap | StringFormatFlags.NoClip)
        { Alignment = StringAlignment.Center, LineAlignment = StringAlignment.Center };
        for (int i = 0; i < 4; i++)
        {
            var box = new RectangleF(positions[2 * i] - w / 2f, positions[2 * i + 1] - h / 2f, w, h);
            g.DrawString("ABCD".Substring(i, 1), font, Brushes.White, box, format);
        }
    }
}
