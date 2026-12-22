using System;
using System.Collections.Generic;

namespace LowLetters
{
    public class WayFinder
    {
        private const int AwayPenalty = 10000;
        private const int MaxTicks = 1000;

        public int[] Find(int startX, int startY, int goalX, int goalY, int[][] ways, int w, int h)
        {
            SafePlace safe = new SafePlace();
            StepOptions options = new StepOptions();
            StepCandidateMaker maker = new StepCandidateMaker();

            int lastTick = LastTickOfWays(ways);
            int first = Need(startX, startY, goalX, goalY);

            for (int ticks = first; ticks <= MaxTicks; ticks++)
            {
                bool blocked = false;
                for (int t = ticks; t <= lastTick; t++)
                {
                    if (!safe.Safe(goalX, goalY, t, ways, w, h))
                    {
                        blocked = true;
                        break;
                    }
                }
                if (blocked)
                {
                    continue;
                }

                int[] way = Build(ticks, startX, startY, goalX, goalY, ways, w, h, safe, options, maker);
                if (way != null)
                {
                    return way;
                }
            }

            return new int[0];
        }

        private static int Need(int x, int y, int goalX, int goalY)
        {
            int dx = goalX - x;
            if (dx < 0)
            {
                dx = -dx;
            }
            int dy = goalY - y;
            if (dy < 0)
            {
                dy = -dy;
            }
            int d = dx > dy ? dx : dy;
            return (d + 9) / 10;
        }

        private static int LastTickOfWays(int[][] ways)
        {
            int last = 0;
            if (ways == null)
            {
                return 0;
            }
            foreach (int[] way in ways)
            {
                if (way == null)
                {
                    continue;
                }
                int t = way.Length / 2 - 1;
                if (t < 0)
                {
                    t = 0;
                }
                if (t > last)
                {
                    last = t;
                }
            }
            return last;
        }

        private int[] Build(int ticks, int startX, int startY, int goalX, int goalY, int[][] ways, int w, int h,
                            SafePlace safe, StepOptions options, StepCandidateMaker maker)
        {
            Dictionary<(int, int), Step>[] layers = new Dictionary<(int, int), Step>[ticks + 1];

            Dictionary<(int, int), Step> layer = new Dictionary<(int, int), Step>();
            layer[(startX, startY)] = new Step { Cost = 0, FromX = startX, FromY = startY };
            layers[0] = layer;

            if (ticks == 0)
            {
                if (startX == goalX && startY == goalY)
                {
                    return new int[] { startX, startY };
                }
                return null;
            }

            for (int t = 1; t <= ticks; t++)
            {
                Dictionary<(int, int), Step> next = new Dictionary<(int, int), Step>();
                int limit = ticks - t;

                foreach (KeyValuePair<(int, int), Step> entry in layers[t - 1])
                {
                    int px = entry.Key.Item1;
                    int py = entry.Key.Item2;

                    int[] cand = maker.Candidate(px, py, goalX, goalY);
                    int candX;
                    int candY;
                    if (cand != null && cand.Length >= 2)
                    {
                        candX = cand[0];
                        candY = cand[1];
                    }
                    else
                    {
                        candX = px;
                        candY = py;
                    }

                    int[] steps = options.From(px, py, goalX, goalY);
                    if (steps == null)
                    {
                        continue;
                    }

                    int cost = entry.Value.Cost;
                    int baseDx = goalX - px;
                    if (baseDx < 0)
                    {
                        baseDx = -baseDx;
                    }
                    int baseDy = goalY - py;
                    if (baseDy < 0)
                    {
                        baseDy = -baseDy;
                    }

                    for (int i = 0; i + 1 < steps.Length; i += 2)
                    {
                        int nx = steps[i];
                        int ny = steps[i + 1];

                        if (Need(nx, ny, goalX, goalY) > limit)
                        {
                            continue;
                        }
                        if (!safe.Safe(nx, ny, t, ways, w, h))
                        {
                            continue;
                        }

                        int add = (nx != candX || ny != candY) ? 1 : 0;

                        int dx = goalX - nx;
                        if (dx < 0)
                        {
                            dx = -dx;
                        }
                        if (dx > baseDx)
                        {
                            add += AwayPenalty;
                        }

                        int dy = goalY - ny;
                        if (dy < 0)
                        {
                            dy = -dy;
                        }
                        if (dy > baseDy)
                        {
                            add += AwayPenalty;
                        }

                        int total = cost + add;
                        (int, int) key = (nx, ny);
                        if (!next.TryGetValue(key, out Step old) || total < old.Cost)
                        {
                            next[key] = new Step { Cost = total, FromX = px, FromY = py };
                        }
                    }
                }

                layers[t] = next;

                if (t == ticks && next.ContainsKey((goalX, goalY)))
                {
                    return Trace(layers, goalX, goalY, ticks);
                }
            }

            return null;
        }

        private static int[] Trace(Dictionary<(int, int), Step>[] layers, int goalX, int goalY, int ticks)
        {
            int[] way = new int[(ticks + 1) * 2];
            int x = goalX;
            int y = goalY;

            for (int t = ticks; t >= 0; t--)
            {
                way[2 * t] = x;
                way[2 * t + 1] = y;
                if (t == 0)
                {
                    break;
                }
                Step step = layers[t][(x, y)];
                x = step.FromX;
                y = step.FromY;
            }

            return way;
        }

        private struct Step
        {
            public int Cost;
            public int FromX;
            public int FromY;
        }
    }
}
