using System.Drawing;

namespace LowLetters;

public class BoxSize
{
    private readonly Font font = new Font("Arial", 48f, FontStyle.Bold, GraphicsUnit.Pixel);

    public Font LetterFont() => font;

    public int[] Measure()
    {
        using var bmp = new Bitmap(1, 1);
        using var g = Graphics.FromImage(bmp);
        float w = 0, h = 0;
        foreach (string s in new[] { "A", "B", "C", "D" })
        {
            SizeF size = g.MeasureString(s, font);
            w = Math.Max(w, size.Width);
            h = Math.Max(h, size.Height);
        }
        return new[] { Even(w), Even(h) };
    }

    private static int Even(float v)
    {
        int n = (int)Math.Ceiling(v);
        return n % 2 == 0 ? n : n + 1;
    }
}
