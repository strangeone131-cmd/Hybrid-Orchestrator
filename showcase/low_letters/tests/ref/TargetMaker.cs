namespace LowLetters;

public class TargetMaker
{
    public int[] Targets(int w, int h) => new[]
    {
        395 - w / 2, 395 - h / 2, 405 + w / 2, 395 - h / 2, 405 + w / 2, 405 + h / 2, 395 - w / 2, 405 + h / 2
    };
}
