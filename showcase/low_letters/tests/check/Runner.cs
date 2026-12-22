using System.Drawing; using System.Drawing.Imaging; using System.Windows.Forms; using LowLetters;
namespace Check;
public static class Runner
{
    static readonly List<string> bad = new(); static int n;
    static string S(object? o) => o is int[] a ? "[" + string.Join(", ", a) + "]" : o?.ToString() ?? "null";
    static void Ok(bool c, string what) { n++; if (!c && bad.Count < 6) bad.Add(what); }
    static void Eq(object? got, object? want, string call) => Ok(S(got) == S(want), $"{call}: expected {S(want)}, got {S(got)}");
    static readonly int[] Corners = { 100,100,700,100,700,700,100,700 }, Next = { 700,100,700,700,100,700,100,100 };
    static readonly (int w, int h)[] Sizes = { (20,20),(200,200),(20,200),(200,20),(60,80),(46,58) };
    static readonly Random rnd = new(7);

    // the design's rules, written once more here so the judge does not lean on the classes under test
    static int Mv(int p, int g) => p + Math.Max(-10, Math.Min(10, g - p));
    static bool Inside(int x, int y, int w, int h) => 2*x >= w && 2*x <= 1600 - w && 2*y >= h && 2*y <= 1600 - h;
    static bool Apart(int x, int y, int u, int v, int w, int h) => Math.Abs(x-u) > w || Math.Abs(y-v) > h;
    static bool Safe(int x, int y, int[] o, int w, int h) => Inside(x,y,w,h) && Enumerable.Range(0, o.Length/2).All(i => Apart(x,y,o[2*i],o[2*i+1],w,h));
    static bool AllHold(int[] p, int w, int h) => Enumerable.Range(0,4).All(i => Safe(p[2*i],p[2*i+1], p.Where((_,k)=>k/2!=i).ToArray(), w, h));
    static int[] Tgt(int w, int h) => new[]{395-w/2,395-h/2,405+w/2,395-h/2,405+w/2,405+h/2,395-w/2,405+h/2};
    static int Need(int p,int g) => (Math.Abs(g-p)+9)/10;
    static bool FreeAt(int x,int y,int t,int[][] ways,int w,int h) => Inside(x,y,w,h) && ways.All(v => { int k=Math.Min(t,v.Length/2-1); return Apart(x,y,v[2*k],v[2*k+1],w,h); });
    static IEnumerable<int> Ax(int p,int g) { yield return p; yield return p-10; yield return p+10; if (g!=p && Math.Abs(g-p)<10) yield return g; }
    static int Aw(int p,int q,int g) => Math.Abs(g-q)>Math.Abs(g-p) ? 10000 : 0;
    // the shortest way and its fewest steps away and detours, worked out apart from the classes under test
    static (int ticks,int detours) Best(int sx,int sy,int gx,int gy,int[][] ways,int w,int h)
    {
        int last=ways.Length==0?0:ways.Max(v=>v.Length/2-1);
        for (int T=Math.Max(Need(sx,gx),Need(sy,gy));T<400;T++)
        {
            if (Enumerable.Range(T,Math.Max(0,last-T+1)).Any(t=>!FreeAt(gx,gy,t,ways,w,h))) continue; var at=new Dictionary<(int,int),int>{[(sx,sy)]=0};
            for (int t=1;t<=T;t++) { var nx=new Dictionary<(int,int),int>(); foreach (var ((x,y),c) in at) foreach (int a in Ax(x,gx)) { if (Need(a,gx)>T-t) continue; foreach (int b in Ax(y,gy)) { if (Need(b,gy)>T-t) continue; int k=c+(a==Mv(x,gx)&&b==Mv(y,gy)?0:1)+Aw(x,a,gx)+Aw(y,b,gy); if (nx.TryGetValue((a,b),out int o)) { if (k<o) nx[(a,b)]=k; } else if (FreeAt(a,b,t,ways,w,h)) nx[(a,b)]=k; } } at=nx; }
            if (at.TryGetValue((gx,gy),out int d)) return (T,d);
        }
        return (-1,-1);
    }
    static string WayFault(int[]? v,int sx,int sy,int gx,int gy,int[][] ways,int w,int h,bool best=true)
    {
        if (v==null || v.Length<2 || v.Length%2!=0) return $"the way {S(v)} is not a list of pairs x, y"; int n=v.Length/2-1; if (v[0]!=sx||v[1]!=sy) return "the way does not begin at the start place"; if (v[2*n]!=gx||v[2*n+1]!=gy) return $"the way ends at ({v[2*n]}, {v[2*n+1]}), not on the goal";
        int det=0; for (int t=1;t<=n;t++) { int x=v[2*t-2],y=v[2*t-1],a=v[2*t],b=v[2*t+1]; if (!Ax(x,gx).Contains(a)||!Ax(y,gy).Contains(b)) return $"tick {t}: the step from ({x}, {y}) to ({a}, {b}) breaks S.6"; if (!FreeAt(a,b,t,ways,w,h)) return $"tick {t}: ({a}, {b}) touches another letter or is outside"; if (a!=Mv(x,gx)||b!=Mv(y,gy)) det++; det+=Aw(x,a,gx)+Aw(y,b,gy); }
        int last=ways.Length==0?0:ways.Max(q=>q.Length/2-1); for (int t=n;t<=last;t++) if (!FreeAt(gx,gy,t,ways,w,h)) return $"tick {t}: standing on its goal the letter is touched by an earlier letter";
        if (!best) return ""; var want=Best(sx,sy,gx,gy,ways,w,h); return (n,det)==want ? "" : $"the way takes {n} ticks with {det/10000} moves away from the goal and {det%10000} detour steps; the best way takes {want.ticks} ticks with {want.detours/10000} moves away and {want.detours%10000} detour steps";
    }
    static int R(int a, int b) => rnd.Next(a, b);
    static int[] Near(int count) => Enumerable.Range(0, count).Select(_ => R(30, 78) * 10).ToArray();

    static Bitmap Canvas() => new(800, 800, PixelFormat.Format32bppArgb);
    static List<Point> Ink(Bitmap b)
    {
        var d = b.LockBits(new Rectangle(0,0,b.Width,b.Height), ImageLockMode.ReadOnly, PixelFormat.Format32bppArgb);
        var px = new int[b.Width*b.Height]; System.Runtime.InteropServices.Marshal.Copy(d.Scan0, px, 0, px.Length); b.UnlockBits(d);
        var l = new List<Point>(); for (int i=0;i<px.Length;i++) if ((px[i] & 0xFFFFFF) != 0) l.Add(new Point(i % b.Width, i / b.Width)); return l;
    }
    static bool InBox(Point q, int x, int y, int w, int h) => q.X >= x-w/2-1 && q.X <= x+w/2+1 && q.Y >= y-h/2-1 && q.Y <= y+h/2+1;

    static void MainWindowT()
    {
        using var f = new MainWindow(); _ = f.Handle;
        Eq(f.ClientSize, new Size(800,800), "ClientSize (the drawing area)");
        Ok(f.FormBorderStyle is FormBorderStyle.FixedSingle or FormBorderStyle.Fixed3D or FormBorderStyle.FixedDialog, $"the window must not be resizable, FormBorderStyle is {f.FormBorderStyle}");
        Ok(!f.MaximizeBox, "the window can be resized with the maximize button"); Eq(f.BackColor.ToArgb(), Color.Black.ToArgb(), "BackColor");
    }
    static void BoxSizeT()
    {
        var b = new BoxSize(); var s = b.Measure(); var font = b.LetterFont();
        Ok(s != null && s.Length == 2, "Measure() must return 2 numbers, w and h"); if (s == null || s.Length != 2) return;
        Ok(s[0]%2==0 && s[1]%2==0, $"w and h must be even, got {S(s)}"); Ok(s[0]<=200 && s[1]<=200, $"w and h must be at most 200, got {S(s)}");
        Eq(b.Measure(), s, "Measure() a second time");
        using var bmp = Canvas(); using var g = Graphics.FromImage(bmp); int mw=0, mh=0;
        foreach (var c in "ABCD") { g.Clear(Color.Black); g.DrawString(c.ToString(), font, Brushes.White, 200, 200); var i = Ink(bmp);
            mw=Math.Max(mw, i.Max(q=>q.X)-i.Min(q=>q.X)+1); mh=Math.Max(mh, i.Max(q=>q.Y)-i.Min(q=>q.Y)+1); }
        Ok(mh >= 20, $"not clearly readable: the letters are only {mh} pixels high");
        Ok(s[0] >= mw && s[1] >= mh, $"the largest drawn letter is {mw} x {mh} pixels and does not fit in w x h {S(s)}");
    }
    static void LetterDrawerT()
    {
        var bs = new BoxSize(); var s = bs.Measure(); int w=s[0], h=s[1]; var f = bs.LetterFont(); var d = new LetterDrawer();
        using var bmp = Canvas(); using var g = Graphics.FromImage(bmp);
        foreach (var p in new[]{ Corners, new[]{300,200,500,300,600,600,200,500}, Tgt(w,h) })
        {
            d.Draw(g, p, f, w, h); var ink = Ink(bmp);
            for (int i=0;i<4;i++) Ok(ink.Count(q => InBox(q,p[2*i],p[2*i+1],w,h)) > 50, $"positions {S(p)}: letter {"ABCD"[i]} is not drawn at ({p[2*i]},{p[2*i+1]})");
            int outside = ink.Count(q => !Enumerable.Range(0,4).Any(i => InBox(q,p[2*i],p[2*i+1],w,h)));
            Ok(outside == 0, $"positions {S(p)}: {outside} lit pixels lie outside the four letter boxes (w={w}, h={h}, centred on the positions): a trail or a letter that is not centred");
            Ok(ink.Any(q => (bmp.GetPixel(q.X,q.Y).ToArgb() & 0xFFFFFF) == 0xFFFFFF), "the letters are not white");
        }
        using var one = Canvas(); using var g1 = Graphics.FromImage(one); var counts = new List<int>(); d.Draw(g1, Corners, f, w, h); var all = Ink(one);
        for (int i=0;i<4;i++) { g1.Clear(Color.Black); using var fmt = new StringFormat(StringFormatFlags.NoClip){Alignment=StringAlignment.Center,LineAlignment=StringAlignment.Center};
            g1.DrawString("ABCD"[i].ToString(), f, Brushes.White, new RectangleF(400-w/2f,400-h/2f,w,h), fmt); var want = Ink(one);
HashSet<(int,int)> Shape(IEnumerable<Point> l) { var z=l.ToList(); if (z.Count==0) return new(); int mx=z.Min(q=>q.X), my=z.Min(q=>q.Y); return z.Select(q=>(q.X-mx,q.Y-my)).ToHashSet(); }
            var A=Shape(all.Where(q=>InBox(q,Corners[2*i],Corners[2*i+1],w,h))); var W=Shape(want); double same=A.Intersect(W).Count()/(double)Math.Max(1,A.Union(W).Count()); Ok(same>0.8, $"the shape at ({Corners[2*i]},{Corners[2*i+1]}) does not look like an upright {"ABCD"[i]}"); }
    }
    static void RunClockT()
    {
        var c = new RunClock(); int k = 0; c.Tick += (_, _) => k++; void Pump(int ms) { var t = System.Diagnostics.Stopwatch.StartNew(); while (t.ElapsedMilliseconds < ms) { Application.DoEvents(); Thread.Sleep(2); } }
        Pump(250); Eq(k, 0, "ticks before Start()"); c.Start(); Pump(60); Eq(k, 0, "ticks in the first 0.06 seconds after Start()"); Pump(1990); Ok(k is >= 15 and <= 21, $"about 20 ticks expected in 2 seconds, got {k}");
        c.Stop(); int was = k; Pump(300); Eq(k, was, "ticks counted 0.3 seconds after Stop()");
    }
    static void RunOrderT()
    {
        foreach (var len in new[]{ (60, 88), (3, 1) })
        {
            var o = new RunOrder(); int a=0, b=0; var got = new List<string>();
            for (int i=0;i<len.Item1+len.Item2+110;i++) { var s = o.Next(a>=len.Item1, b>=len.Item2); got.Add(s); if (s=="step1") a++; if (s=="step2") b++; }
            var want = Enumerable.Repeat("step1",len.Item1).Concat(Enumerable.Repeat("wait",50)).Concat(Enumerable.Repeat("step2",len.Item2)).Concat(Enumerable.Repeat("wait",50)).Append("close").Concat(Enumerable.Repeat("none",9)).ToList();
            string Runs(List<string> l) { var r = new List<string>(); int i=0; while (i<l.Count) { int j=i; while (j<l.Count && l[j]==l[i]) j++; r.Add($"{l[i]} x{j-i}"); i=j; } return string.Join(", ", r); }
            Eq(Runs(got), Runs(want), $"answers of Next, one call per tick, when phase 1 needs {len.Item1} steps and phase 2 needs {len.Item2}");
        }
    }
    static void Phase1StepT()
    {
        var s = new Phase1Step(); var p = (int[])Corners.Clone();
        for (int k=1;k<=60;k++) { var q = (int[])p.Clone(); var r = s.Step(p); Eq(p, q, "the array passed to Step must not be changed"); p = r;
            Eq(p, new[]{100+10*k,100,700,100+10*k,700-10*k,700,100,700-10*k}, $"positions after step {k}"); Eq(s.Finished(p), k==60, $"Finished after step {k}"); }
        Eq(s.Step(p), Next, "Step when all letters have arrived");
        Eq(s.Step(new[]{693,100,700,696,107,700,100,104}), Next, "Step with less than 10 pixels to go"); Eq(s.Finished(Corners), false, "Finished at the start");
        foreach (int i in Enumerable.Range(0,8)) { var q=(int[])Next.Clone(); q[i]+=1; Eq(s.Finished(q), false, $"Finished({S(q)})"); }
    }
    static void Phase1GuardT()
    {
        var g = new Phase1Guard(); void T(int[] p,int w,int h) => Eq(g.Holds(p,w,h), AllHold(p,w,h), $"Holds({S(p)}, w={w}, h={h})");
        foreach (var (w,h) in Sizes) { T(Corners,w,h); T(Tgt(w,h),w,h);
            T(new[]{300,300,300+w,300,600,600,100,700},w,h); T(new[]{300,300,301+w,300,600,600,100,700},w,h); T(new[]{300,300,300,300+h,600,600,100,700},w,h); T(new[]{300,300,300,301+h,600,600,100,700},w,h);
            T(new[]{w/2,h/2,700,100,700,700,100,700},w,h); T(new[]{w/2-1,300,700,100,700,700,300,700},w,h); T(new[]{100,100,700,100,800-w/2,800-h/2,100,700},w,h); T(new[]{100,100,700,100,801-w/2,500,100,700},w,h); T(new[]{100,100,700,100,700,801-h/2,100,700},w,h); }
        for (int i=0;i<300;i++) { var (w,h)=Sizes[R(0,6)]; T(Near(8),w,h); }
    }
    static void StepCandidateMakerT()
    {
        var c = new StepCandidateMaker(); void T(int x,int y,int a,int b) => Eq(c.Candidate(x,y,a,b), x==a&&y==b ? new int[0] : new[]{Mv(x,a),Mv(y,b)}, $"Candidate({x}, {y}, {a}, {b})");
        T(100,100,365,355); T(700,100,435,355); T(700,700,435,445); T(100,700,365,445); T(360,350,365,355); T(365,200,365,355); T(200,355,365,355); T(365,355,365,355); T(368,341,365,355); for (int i=0;i<200;i++) T(R(20,780),R(20,780),R(300,500),R(300,500));
    }
    static int[] Straight(int x,int y,int gx,int gy) { var l=new List<int>{x,y}; while (x!=gx||y!=gy) { x=Mv(x,gx); y=Mv(y,gy); l.Add(x); l.Add(y); } return l.ToArray(); }
    static void SafePlaceT()
    {
        var s=new SafePlace(); void T(int x,int y,int t,int[][] v,int w,int h) => Eq(s.Safe(x,y,t,v,w,h),FreeAt(x,y,t,v,w,h),$"Safe({x}, {y}, tick {t}, ways {string.Join(" and ",v.Select(S))}, w={w}, h={h})"); var none=new int[0][];
        foreach (var (w,h) in Sizes) { T(w/2,h/2,0,none,w,h); T(w/2-1,300,0,none,w,h); T(800-w/2,800-h/2,0,none,w,h); T(801-w/2,300,0,none,w,h); T(300,801-h/2,0,none,w,h); T(300,h/2-1,0,none,w,h); var v=new[]{new[]{300,300,310,310,320,320}}; foreach (int t in new[]{0,1,2,3,50}) { T(320+w,320,t,v,w,h); T(321+w,320,t,v,w,h); T(320,320+h,t,v,w,h); T(320,321+h,t,v,w,h); T(300-w,300,t,v,w,h); T(299-w,300,t,v,w,h); } }
        for (int i=0;i<400;i++) { var (w,h)=Sizes[R(0,6)]; T(R(2,78)*10,R(2,78)*10,R(0,40),new[]{Straight(700,100,R(300,500),R(300,500)),Straight(100,R(1,8)*100,400,400)},w,h); }
    }
    static void StepOptionsT()
    {
        var o=new StepOptions(); void T(int x,int y,int gx,int gy) { var r=o.From(x,y,gx,gy); Ok(r.Length%2==0,"From must return pairs"); string L(IEnumerable<(int,int)> l)=>string.Join(" ",l.OrderBy(q=>q)); var got=Enumerable.Range(0,r.Length/2).Select(i=>(r[2*i],r[2*i+1])); Eq(L(got),L(Ax(x,gx).SelectMany(a=>Ax(y,gy).Select(b=>(a,b)))),$"From({x}, {y}, {gx}, {gy}), sorted"); }
        T(300,300,365,355); T(360,300,365,355); T(365,300,365,355); T(362,351,365,355); T(365,355,365,355); T(355,345,365,355); T(369,358,365,355); for (int i=0;i<100;i++) T(R(20,780),R(20,780),R(300,500),R(300,500));
    }
    static void WayFinderT()
    {
        var f=new WayFinder(); var clock=System.Diagnostics.Stopwatch.StartNew(); void T(int sx,int sy,int gx,int gy,int[][] v,int w,int h) { if (bad.Count>=3) return; var r=f.Find(sx,sy,gx,gy,v,w,h); var y=WayFault(r,sx,sy,gx,gy,v,w,h); Ok(y=="",$"Find(({sx}, {sy}) to ({gx}, {gy}), {v.Length} earlier ways, w={w}, h={h}): {y}"); }
        T(700,100,369,365,new int[0][],52,60); T(300,300,300,300,new int[0][],52,60); T(200,400,600,400,new[]{Straight(600,400,200,400)},60,60); T(200,400,600,400,new[]{new[]{400,400}},60,80);
        T(400,300,400,400,new[]{Straight(700,400,100,400)},52,60);
        foreach (var (w,h) in Sizes.Append((52,60)).Append((120,40))) { var g=Tgt(w,h); var ways=new List<int[]>(); for (int i=0;i<4;i++) { T(Next[2*i],Next[2*i+1],g[2*i],g[2*i+1],ways.ToArray(),w,h); if (bad.Count>0) return; ways.Add(f.Find(Next[2*i],Next[2*i+1],g[2*i],g[2*i+1],ways.ToArray(),w,h)); } }
        Ok(clock.ElapsedMilliseconds<30000,$"too slow: {clock.ElapsedMilliseconds/1000} s");
    }
    static void WayPlannerT()
    { var p=new WayPlanner(); foreach (var (w,h) in Sizes.Append((52,60)).Append((120,40))) { var g=Tgt(w,h); var v=p.Plan(Next,g,w,h); Ok(v!=null&&v.Length==4,"Plan must return 4 ways"); if (v==null||v.Length!=4) return; for (int i=0;i<4;i++) { var y=WayFault(v[i],Next[2*i],Next[2*i+1],g[2*i],g[2*i+1],v.Take(i).ToArray(),w,h); Ok(y=="",$"w={w}, h={h}, way of {"ABCD"[i]}: {y}"); } } }
    static bool every=false;
    static void Phase2RunT()
    {
        var sizes=new List<(int w,int h)>{(52,60)}; int by=every?2:36; for (int w=20;w<=200;w+=by) for (int h=20;h<=200;h+=by) sizes.Add((w,h)); int worst=0, most=0; var gate=new object();
        Parallel.ForEach(sizes,new ParallelOptions{MaxDegreeOfParallelism=6},z =>
        {
            var (w,h)=z; if (bad.Count>=3) return; var g=Tgt(w,h); var r=new Phase2Run(); var again=new Phase2Run(); var p=(int[])Next.Clone(); string why=""; int k=0; var det=new int[4];
            while (why=="" && k<1000 && !p.SequenceEqual(g)) { k++; var q=r.Step(w,h); if (q==null||q.Length!=8) { why="Step did not return 8 numbers"; break; }
                for (int i=0;i<8;i++) if (!Ax(p[i],g[i]).Contains(q[i])) why=$"S.6 broken: number {i} went from {p[i]} to {q[i]}"; if (!AllHold(q,w,h)) why=$"S.8 or S.9 broken at {S(q)}"; if (!q.SequenceEqual(again.Step(w,h))) why="C4.8 broken: a second run went another way";
                for (int i=0;i<4;i++) if (q[2*i]!=Mv(p[2*i],g[2*i])||q[2*i+1]!=Mv(p[2*i+1],g[2*i+1])) det[i]++; p=q; }
            if (why=="" && !p.SequenceEqual(g)) why="not finished in 1000 ticks"; if (why=="" && det[0]>0) why=$"C4.4 broken: A has the first right of way but left its straight way {det[0]} times"; if (why=="" && k>70) why=$"{k} ticks: the letters do not go straight to the centre"; if (why=="" && !r.Step(w,h).SequenceEqual(g)) why="Step after the end must keep the letters on their targets";
            lock (gate) { Ok(why=="",$"w={w}, h={h}, tick {k}: {why}"); worst=Math.Max(worst,k); most=Math.Max(most,det.Max()); }
        });
        Console.WriteLine($"{sizes.Count} box sizes, slowest {worst} ticks, most detour steps of one letter {most}");
    }
    static void Phase2FinishT() { var f=new Phase2Finish(); foreach (var (w,h) in Sizes) { var t=Tgt(w,h); Eq(f.Finished((int[])t.Clone(),t),true,"Finished on the targets"); for (int i=0;i<8;i++) { var q=(int[])t.Clone(); q[i]+=i%2==0?1:-1; Eq(f.Finished(q,t),false,$"Finished with number {i} one pixel off"); } } }

    static void ProgramT(string? shots)
    {
        var s = new BoxSize().Measure(); int w=s[0], h=s[1]; var path = new List<int[]>{ (int[])Corners.Clone() };
        for (int k=1;k<=60;k++) path.Add(new[]{100+10*k,100,700,100+10*k,700-10*k,700,100,700-10*k}); int p1=60; var p=Next; var run2=new Phase2Run(); while (!p.SequenceEqual(Tgt(w,h)) && path.Count<1100) { p=run2.Step(w,h); path.Add(p); }
        Exception? boom=null; var watch=System.Diagnostics.Stopwatch.StartNew(); var main = typeof(LowLetters.Program).GetMethod("Main", System.Reflection.BindingFlags.Static|System.Reflection.BindingFlags.Public|System.Reflection.BindingFlags.NonPublic)!;
        var th=new Thread(() => { try { main.Invoke(null, main.GetParameters().Length==0 ? null : new object[]{ new string[0] }); } catch (Exception e) { boom=e.InnerException??e; } }) { IsBackground=true }; th.SetApartmentState(ApartmentState.STA); th.Start();
        Form? f=null; while (f==null && watch.ElapsedMilliseconds<8000 && th.IsAlive) { Thread.Sleep(10); try { f=Application.OpenForms.Count>0 ? Application.OpenForms[0] : null; } catch {} }
        if (f==null) { Ok(false, "no window appeared: " + boom?.Message); return; }
        int redraws=0; double shut=-1; try { f.Invoke(() => f.Invalidated += (_, _) => redraws++); f.Invoke(() => f.FormClosed += (_, _) => shut=watch.Elapsed.TotalSeconds); } catch {} double[]? off=null; int last=-1, seen=0; double endP1=-1, startP2=-1, endP2=-1, closed; var t0=watch.Elapsed.TotalSeconds; int shot=0;
        while (th.IsAlive && watch.ElapsedMilliseconds<60000 && bad.Count==0)
        {
            Bitmap? b=null; try { f.Invoke(() => { if (shots==null) f.Opacity=0; if (f.Visible && f.ClientSize.Width>0) { var full=new Bitmap(f.Width,f.Height); f.DrawToBitmap(full,new Rectangle(0,0,f.Width,f.Height)); var o=f.PointToScreen(Point.Empty); b=full.Clone(new Rectangle(o.X-f.Left,o.Y-f.Top,f.ClientSize.Width,f.ClientSize.Height),PixelFormat.Format32bppArgb); full.Dispose(); } }); } catch { break; }
            if (b==null) { Thread.Sleep(10); continue; } double now=watch.Elapsed.TotalSeconds-t0; var ink=Ink(b); int best=-1; double bd=1e9;
            for (int k=Math.Max(0,last);k<path.Count;k++) { var q=path[k]; double worst=0; for (int i=0;i<4&&worst<1e8;i++) { var m=ink.Where(a=>InBox(a,q[2*i],q[2*i+1],w,h)).ToList(); if (m.Count<50) { worst=1e9; break; } double cx=m.Average(a=>a.X)-q[2*i], cy=m.Average(a=>a.Y)-q[2*i+1]; if (off!=null) worst=Math.Max(worst,Math.Abs(cx-off[2*i])+Math.Abs(cy-off[2*i+1])); } if (worst<bd) { bd=worst; best=k; } if (off==null || (bd<1 && k>last+12)) break; }
            if (off==null) { Ok(best==0, "the four letters do not stand at their corner points when the window opens"); if (best!=0) break; off=new double[8]; for (int i=0;i<4;i++) { var m=ink.Where(a=>InBox(a,Corners[2*i],Corners[2*i+1],w,h)).ToList(); off[2*i]=m.Average(a=>a.X)-Corners[2*i]; off[2*i+1]=m.Average(a=>a.Y)-Corners[2*i+1]; } }
            Ok(bd<4, $"after {now:F1} s the picture matches no step of the design (last matched step {last} of {path.Count-1})"); if (bd>=4) { if (shots!=null) b.Save(Path.Combine(shots,"mismatch.png")); break; }
            int stray=ink.Count(a=>!Enumerable.Range(0,4).Any(i=>InBox(a,path[best][2*i],path[best][2*i+1],w,h))); Ok(stray==0, $"after {now:F1} s {stray} lit pixels lie outside the letters (a trail)");
            if (best>=p1 && endP1<0) endP1=now; if (best>p1 && startP2<0) startP2=now; if (best==path.Count-1 && endP2<0) endP2=now; if (best!=last) seen++; last=best;
            if (shots!=null) { int[] at={0,30,60,70,80,86,90,path.Count-1}; if (shot<at.Length && best>=at[shot]) b.Save(Path.Combine(shots,$"{shot++}_step{best}.png")); }
            b.Dispose(); Thread.Sleep(15);
        }
        th.Join(3000); closed=(shut>0?shut:watch.Elapsed.TotalSeconds)-t0; if (bad.Count>0) return; Ok(boom==null, "the program stopped with an error: "+boom?.Message); Ok(!th.IsAlive, "the program did not close by itself within 60 seconds"); Eq(last, path.Count-1, "last step of the design that was shown");
        Ok(redraws >= path.Count-10, $"the window was asked to redraw only {redraws} times for {path.Count-1} steps");
        Ok(endP1 is > 5.5 and < 8, $"phase 1 took {endP1:F1} s, about 6 expected"); Ok(startP2-endP1 is > 4.8 and < 6.2, $"the first wait took {startP2-endP1:F1} s, 5 expected"); Ok(closed-endP2 is > 4.8 and < 6.2, $"the last wait took {closed-endP2:F1} s, 5 expected");
        Console.WriteLine($"box {w}x{h}, {path.Count-1} steps, {seen} seen; phase 1 done {endP1:F1} s, phase 2 from {startP2:F1} to {endP2:F1} s, closed {closed:F1} s");
    }

    [STAThread] public static int Main(string[] a)
    {
        var all = new Dictionary<string, Action>{ ["MainWindow"]=MainWindowT,["BoxSize"]=BoxSizeT,["LetterDrawer"]=LetterDrawerT,["RunClock"]=RunClockT,["RunOrder"]=RunOrderT,["Phase1Step"]=Phase1StepT,["Phase1Guard"]=Phase1GuardT,
          ["StartPositions"]=()=>Eq(new StartPositions().Get(),Next,"Get()"),["TargetMaker"]=()=>{ for (int w=20;w<=200;w+=2) for (int h=20;h<=200;h+=6) Eq(new TargetMaker().Targets(w,h),Tgt(w,h),$"Targets({w}, {h})"); },
          ["StepCandidateMaker"]=StepCandidateMakerT,["SafePlace"]=SafePlaceT,["StepOptions"]=StepOptionsT,["WayFinder"]=WayFinderT,["WayPlanner"]=WayPlannerT,["Phase2Run"]=Phase2RunT,["Phase2Finish"]=Phase2FinishT,["Program"]=()=>ProgramT(a.Length>1?a[1]:null) };
        Application.SetUnhandledExceptionMode(UnhandledExceptionMode.ThrowException);
        every=a.Length>1 && a[1]=="every"; if (every) a=new[]{a[0]};
        int rc=0; foreach (var k in a[0]=="all" ? all.Keys.ToArray() : a[0].Split(',')) { bad.Clear(); n=0; try { all[k](); } catch (Exception e) { bad.Add($"it threw {e.GetType().Name}: {e.Message}"); }
            Console.WriteLine($"{(bad.Count==0?"PASS":"FAIL")} {k} ({n} checks)"); foreach (var x in bad) Console.WriteLine("  - "+x); if (bad.Count>0) rc=1; }
        return rc;
    }
}
