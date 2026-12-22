using System;
using System.Drawing;
using System.Drawing.Text;
using System.Windows.Forms;

namespace LowLetters
{
    public class BoxSize
    {
        private Font _font = null;
        private bool _measured = false;
        private int _w = 0;
        private int _h = 0;
        private float _points = 60F;

        public Font LetterFont()
        {
            if (_font != null)
            {
                return _font;
            }

            FontFamily family = PickFamily();
            _points = 60F;

            while (true)
            {
                Font f = new Font(family, _points, FontStyle.Regular, GraphicsUnit.Point);
                int w;
                int h;
                MeasureWith(f, out w, out h);

                if (w <= 200 && h <= 200)
                {
                    _font = f;
                    return _font;
                }

                f.Dispose();
                _points -= 1F;
            }
        }

        public int[] Measure()
        {
            if (!_measured)
            {
                LetterFont();
                MeasureWith(_font, out _w, out _h);
                _measured = true;
            }

            return new int[] { _w, _h };
        }

        private static FontFamily PickFamily()
        {
            string[] wanted = new string[] { "Segoe UI", "Arial", "Microsoft Sans Serif" };
            FontFamily[] families = FontFamily.Families;

            for (int i = 0; i < wanted.Length; i++)
            {
                for (int j = 0; j < families.Length; j++)
                {
                    if (string.Equals(wanted[i], families[j].Name, StringComparison.OrdinalIgnoreCase))
                    {
                        return families[j];
                    }
                }
            }

            return FontFamily.GenericSansSerif;
        }

        private void MeasureWith(Font f, out int w, out int h)
        {
            Bitmap bmp = new Bitmap(800, 800);
            Graphics g = Graphics.FromImage(bmp);
            g.PageUnit = GraphicsUnit.Pixel;

            string[] letters = new string[] { "A", "B", "C", "D" };
            int maxW = 0;
            int maxH = 0;

            for (int i = 0; i < letters.Length; i++)
            {
                Size s = TextRenderer.MeasureText(g, letters[i], f, Size.Empty, TextFormatFlags.NoPadding);

                if (s.Width > maxW)
                {
                    maxW = s.Width;
                }

                if (s.Height > maxH)
                {
                    maxH = s.Height;
                }
            }

            g.Dispose();
            bmp.Dispose();

            w = maxW + (maxW % 2);
            h = maxH + (maxH % 2);
        }
    }
}
