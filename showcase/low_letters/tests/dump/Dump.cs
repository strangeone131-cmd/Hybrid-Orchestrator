using LowLetters;
public static class Dump { public static void Main() { var s=new BoxSize().Measure(); var t=new TargetMaker().Targets(s[0],s[1]); var r=new Phase2Run(); int[] p=new StartPositions().Get(); var l=new List<string>{string.Join(",",p)}; while(!p.SequenceEqual(t)){p=r.Step(s[0],s[1]);l.Add(string.Join(",",p));} Console.WriteLine("[["+string.Join("],[",l)+"]]"); } }
