using System;
using System.Collections.Generic;
using System.Diagnostics;

namespace LowLetters
{
    public class WayFinder
    {
        private const int MaxTicks = 1000;
        private const long TimeLimitMs = 900;

        private readonly SafePlace _safe = new SafePlace();
        private readonly StepOptions _steps = new StepOptions();
        private readonly StepCandidateMaker _maker = new StepCandidateMaker();

        public int[] Find(int startX, int startY, int goalX, int goalY, int[][] ways, int w, int h)
        {
            int lastTick = 0;
            if (ways != null)
            {
                for (int i = 0; i < ways.Length; i++)
                {
                    int len = ways[i] == null ? 0 : ways[i].Length;
                    int t = len - 1;
                    if (t > lastTick)
                    {
                        lastTick = t;
                    }
                }
            }

            var watch = Stopwatch.StartNew();
            int first = Need(startX, startY, goalX, goalY);
            for (int ticks = first; ticks <= MaxTicks; ticks++)
            {
                if (watch.ElapsedMilliseconds > TimeLimitMs)
                {
                    break;
                }

                bool skip = false;
                for (int t = ticks; t <= lastTick; t++)
                {
                    if (!_safe.Safe(goalX, goalY, t, ways, w, h))
                    {
                        skip = true;
                        break;
                    }
                }
                if (skip)
                {
                    continue;
                }

                int[] way = Build(ticks, startX, startY, goalX, goalY, ways, w, h, watch);
                if (way != null)
                {
                    return way;
                }
            }

            return new int[0];
        }

        private int[] Build(int ticks, int startX, int startY, int goalX, int goalY, int[][] ways, int w, int h, Stopwatch watch)
        {
            long startKey = Key(startX, startY);
            long goalKey = Key(goalX, goalY);

            var prev = new Dictionary<long, Node>();
            prev[startKey] = new Node(0, -1L);

            var cur = new Dictionary<long, Node>();
            var wanted = new int[2];

            for (int t = 1; t <= ticks; t++)
            {
                if (watch.ElapsedMilliseconds > TimeLimitMs)
                {
                    return null;
                }

                cur.Clear();
                int left = ticks - t;

                foreach (KeyValuePair<long, Node> entry in prev)
                {
                    long fromKey = entry.Key;
                    int x = (int)(fromKey >> 32);
                    int y = (int)(fromKey & 0xFFFFFFFFL);

                    int[] cand = _maker.Candidate(x, y, goalX, goalY);
                    if (cand != null && cand.Length >= 2)
                    {
                        wanted[0] = cand[0];
                        wanted[1] = cand[1];
                    }
                    else
                    {
                        wanted[0] = x;
                        wanted[1] = y;
                    }

                    int[] options = _steps.From(x, y, goalX, goalY);
                    if (options == null)
                    {
                        continue;
                    }

                    for (int i = 0; i + 1 < options.Length; i += 2)
                    {
                        int px = options[i];
                        int py = options[i + 1];

                        if (Need(px, py, goalX, goalY) > left)
                        {
                            continue;
                        }
                        if (!_safe.Safe(px, py, t, ways, w, h))
                        {
                            continue;
                        }

                        long key = Key(px, py);
                        int detours = entry.Value.Detours + ((px == wanted[0] && py == wanted[1]) ? 0 : 1);

                        if (cur.TryGetValue(key, out Node old))
                        {
                            if (detours < old.Detours)
                            {
                                cur[key] = new Node(detours, fromKey);
                            }
                        }
                        else
                        {
                            cur[key] = new Node(detours, fromKey);
                        }
                    }
                }

                if (cur.Count == 0)
                {
                    return null;
                }

                var swap = prev;
                prev = cur;
                cur = swap;
            }

            if (!prev.TryGetValue(goalKey, out Node found))
            {
                return null;
            }

            int[] way = new int[2 * (ticks + 1)];
            long key = goalKey;
            for (int t = ticks; t >= 0; t--)
            {
                way[2 * t] = (int)(key >> 32);
                way[2 * t + 1] = (int)(key & 0xFFFFFFFFL);
                if (!prev.TryGetValue(key, out Node node))
                {
                    return null;
                }
                key = node.From;
            }

            return way;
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
            int cheb = dx > dy ? dx : dy;
            return (cheb + 9) / 10;
        }

        private static long Key(int x, int y)
        {
            return ((long)x << 32) | (uint)y;
        }

        private struct Node
        {
            public readonly int Detours;
            public readonly long From;

            public Node(int detours, long from)
            {
                Detours = detours;
                From = from;
            }
        }
    }
}
