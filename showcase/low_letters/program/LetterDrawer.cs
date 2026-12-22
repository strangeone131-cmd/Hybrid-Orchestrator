using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Text;

namespace LowLetters
{
    public class LetterDrawer
    {
        public void Draw(Graphics g, int[] positions, Font font, int w, int h)
        {
            g.FillRectangle(Brushes.Black, 0, 0, 800, 800);

            StringFormat format = new StringFormat();
            try
            {
                format.Alignment = StringAlignment.Center;
                format.LineAlignment = StringAlignment.Center;
                format.FormatFlags = StringFormatFlags.NoWrap;

                string[] letters = { "A", "B", "C", "D" };

                for (int i = 0; i < 4; i++)
                {
                    RectangleF box = new RectangleF(
                        positions[2 * i] - w / 2,
                        positions[2 * i + 1] - h / 2,
                        w,
                        h);

                    g.DrawString(letters[i], font, Brushes.White, box, format);
                }
            }
            finally
            {
                format.Dispose();
            }
        }
    }
}
