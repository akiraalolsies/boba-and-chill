// Boba & Chill hero animation renderer.
// Draws every frame with System.Drawing (built into Windows), then ffmpeg encodes the PNGs.
// Run it with video-source\render.ps1.
using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.Drawing.Text;
using System.IO;

public class BobaScene
{
    int W, H; double S, cx, top; bool text;
    double cupH, topW, botW, wall, bottom;
    const double G = 2.4;           // gravity in S per s^2 (low = slow-motion feel)
    const double FILL0 = 2.5, FILL1 = 5.0, POUR0 = 2.3, POUR1 = 4.95;
    const double POP_UP = 5.3, POP_AT = 5.75;

    class Pearl { public double x0, y0, tx, ty, tl, fall, r; }
    class Drop { public double ts, vx, vy, r, life; }
    List<Pearl> pearls = new List<Pearl>();
    List<Drop> splash = new List<Drop>();
    List<Drop> burst = new List<Drop>();
    double[] bubX, bubSpd, bubPh, bubR;
    double[][] bokeh;

    static float F(double v) { return (float)v; }
    static double Clamp(double v, double a, double b) { return v < a ? a : (v > b ? b : v); }
    static double EaseOut(double t) { t = Clamp(t, 0, 1); return 1 - Math.Pow(1 - t, 3); }
    static double EaseIn(double t) { t = Clamp(t, 0, 1); return t * t * t; }
    static double EaseInOut(double t) { t = Clamp(t, 0, 1); return t < .5 ? 4 * t * t * t : 1 - Math.Pow(-2 * t + 2, 3) / 2; }
    static Color Hex(string h, int a)
    {
        int v = Convert.ToInt32(h.TrimStart('#'), 16);
        return Color.FromArgb((int)Clamp(a, 0, 255), (v >> 16) & 255, (v >> 8) & 255, v & 255);
    }

    public BobaScene(int w, int h, double s, double cupCenterX, double cupTop, bool withText)
    {
        W = w; H = h; S = s; cx = cupCenterX; top = cupTop; text = withText;
        cupH = 0.62 * S; topW = 0.36 * S; botW = 0.27 * S; wall = 0.007 * S; bottom = top + cupH;
        Random rnd = new Random(7);

        // Pearls: packed rows at the bottom, lowest row lands first.
        double r = 0.022 * S; int idx = 0;
        for (int row = 0; row < 4; row++)
        {
            double y = bottom - wall - r - row * 1.72 * r;
            double hw = HalfW(y) - r * 1.05;
            int n = (int)Math.Floor(2 * hw / (2.08 * r)) + 1;
            if (row == 3) n = Math.Max(2, n - 3);
            double span = (n - 1) * 2.08 * r;
            double off = (row % 2 == 1) ? 0.45 * r : 0;
            for (int i = 0; i < n; i++)
            {
                Pearl p = new Pearl();
                p.r = r * (0.92 + 0.16 * rnd.NextDouble());
                p.tx = Clamp(cx - span / 2 + i * 2.08 * r + off + (rnd.NextDouble() - .5) * 0.25 * r, cx - hw, cx + hw);
                p.ty = y + (rnd.NextDouble() - .5) * 0.2 * r;
                p.y0 = -p.r - rnd.NextDouble() * 0.12 * S;
                p.x0 = Clamp(p.tx + (rnd.NextDouble() - .5) * 0.08 * S, cx - 0.12 * S, cx + 0.12 * S);
                p.fall = Math.Sqrt(2 * (p.ty - p.y0) / (G * S));
                p.tl = 1.0 + idx * 0.055 + rnd.NextDouble() * 0.02;
                pearls.Add(p); idx++;
            }
        }
        // Splash droplets where the pour hits the surface.
        for (double ts = 2.55; ts < 4.85; ts += 0.035)
        {
            Drop d = new Drop();
            d.ts = ts; d.vx = (rnd.NextDouble() - .5) * 0.9 * S; d.vy = -(0.35 + rnd.NextDouble() * 0.5) * S;
            d.r = (0.004 + rnd.NextDouble() * 0.005) * S; d.life = 0.38;
            splash.Add(d);
        }
        // Popping boba burst droplets.
        for (int i = 0; i < 18; i++)
        {
            double a = i / 18.0 * Math.PI * 2 + (rnd.NextDouble() - .5) * 0.3;
            double sp = (0.5 + rnd.NextDouble() * 0.45) * S;
            Drop d = new Drop();
            d.ts = POP_AT; d.vx = Math.Cos(a) * sp; d.vy = Math.Sin(a) * sp - 0.15 * S;
            d.r = (0.006 + rnd.NextDouble() * 0.009) * S; d.life = 0.95;
            burst.Add(d);
        }
        // Fizz bubbles inside the drink.
        int nb = 42; bubX = new double[nb]; bubSpd = new double[nb]; bubPh = new double[nb]; bubR = new double[nb];
        for (int i = 0; i < nb; i++)
        {
            bubX[i] = (rnd.NextDouble() * 2 - 1) * 0.8;
            bubSpd[i] = (0.05 + rnd.NextDouble() * 0.12) * S;
            bubPh[i] = rnd.NextDouble() * cupH;
            bubR[i] = (0.0025 + rnd.NextDouble() * 0.004) * S;
        }
        // Soft background bokeh.
        bokeh = new double[9][];
        for (int i = 0; i < bokeh.Length; i++)
            bokeh[i] = new double[] { rnd.NextDouble() * W, rnd.NextDouble() * H, (0.05 + rnd.NextDouble() * 0.14) * S, rnd.NextDouble() * 6.28 };
    }

    double HalfW(double y)
    {
        double f = Clamp((y - top) / cupH, 0, 1);
        return (topW / 2 + (botW / 2 - topW / 2) * f) - wall;
    }
    double Fill(double t) { return EaseInOut((t - FILL0) / (FILL1 - FILL0)); }
    double SurfBase(double t) { return bottom - wall - Fill(t) * 0.84 * (cupH - wall); }
    double Amp(double t)
    {
        if (Fill(t) <= 0) return 0;
        double a = t < POUR1 ? 1 : Math.Exp(-(t - POUR1) * 1.6);
        return 0.011 * S * Math.Max(a, 0.18);
    }
    double SurfY(double x, double t)
    {
        double a = Amp(t);
        return SurfBase(t) + a * Math.Sin(x / S * 28 + t * 6) + a * 0.5 * Math.Sin(x / S * 61 - t * 10);
    }
    double StreamX(double t) { return cx + 0.05 * S + 0.004 * S * Math.Sin(t * 9); }

    GraphicsPath CupPath(double inset)
    {
        GraphicsPath p = new GraphicsPath();
        double ht = topW / 2 - inset, hb = botW / 2 - inset;
        p.AddPolygon(new PointF[] {
            new PointF(F(cx - ht), F(top)), new PointF(F(cx + ht), F(top)),
            new PointF(F(cx + hb), F(bottom - inset)), new PointF(F(cx - hb), F(bottom - inset)) });
        return p;
    }

    void Circle(Graphics g, Brush b, double x, double y, double r) { g.FillEllipse(b, F(x - r), F(y - r), F(2 * r), F(2 * r)); }

    void DrawPearl(Graphics g, double x, double y, double r, bool wet)
    {
        using (GraphicsPath gp = new GraphicsPath())
        {
            gp.AddEllipse(F(x - r), F(y - r), F(2 * r), F(2 * r));
            using (PathGradientBrush pb = new PathGradientBrush(gp))
            {
                pb.CenterPoint = new PointF(F(x - r * .35), F(y - r * .35));
                pb.CenterColor = wet ? Hex("#7d3a45", 255) : Hex("#7a4a2e", 255);
                pb.SurroundColors = new Color[] { wet ? Hex("#2f0f1a", 255) : Hex("#26140c", 255) };
                g.FillPath(pb, gp);
            }
        }
        using (SolidBrush hl = new SolidBrush(Color.FromArgb(150, 255, 255, 255)))
            g.FillEllipse(hl, F(x - r * .55), F(y - r * .62), F(r * .5), F(r * .34));
    }

    void DrawPopBoba(Graphics g, double x, double y, double r, double sx, int alpha)
    {
        using (GraphicsPath gp = new GraphicsPath())
        {
            gp.AddEllipse(F(x - r * sx), F(y - r / sx), F(2 * r * sx), F(2 * r / sx));
            using (PathGradientBrush pb = new PathGradientBrush(gp))
            {
                pb.CenterPoint = new PointF(F(x - r * .3), F(y - r * .3));
                pb.CenterColor = Hex("#ff9db6", alpha);
                pb.SurroundColors = new Color[] { Hex("#e8335f", alpha) };
                g.FillPath(pb, gp);
            }
        }
        using (SolidBrush hl = new SolidBrush(Color.FromArgb(alpha * 200 / 255, 255, 255, 255)))
            g.FillEllipse(hl, F(x - r * .55), F(y - r * .6), F(r * .55), F(r * .38));
    }

    public void Draw(Graphics g, double t)
    {
        g.SmoothingMode = SmoothingMode.AntiAlias;
        g.TextRenderingHint = TextRenderingHint.AntiAliasGridFit;

        // 1. Background: strawberry pink → cream → sky blue
        using (LinearGradientBrush bg = new LinearGradientBrush(new PointF(0, 0), new PointF(F(W), F(H)), Color.Black, Color.White))
        {
            ColorBlend cb = new ColorBlend();
            cb.Colors = new Color[] { Hex("#ffc6da", 255), Hex("#faf6ec", 255), Hex("#cbe6f8", 255) };
            cb.Positions = new float[] { 0f, .52f, 1f };
            bg.InterpolationColors = cb;
            g.FillRectangle(bg, 0, 0, W, H);
        }
        using (SolidBrush bk = new SolidBrush(Color.FromArgb(55, 255, 255, 255)))
            foreach (double[] b in bokeh)
                Circle(g, bk, b[0] + Math.Sin(t * 0.6 + b[3]) * 0.02 * S, b[1] + Math.Cos(t * 0.5 + b[3]) * 0.02 * S, b[2]);

        // 2. Shadow
        using (SolidBrush sh = new SolidBrush(Color.FromArgb(38, 40, 25, 30)))
            g.FillEllipse(sh, F(cx - botW * .7), F(bottom - 0.012 * S), F(botW * 1.4), F(0.04 * S));

        GraphicsPath inner = CupPath(wall);
        GraphicsPath outer = CupPath(0);
        Region contents = new Region(inner);
        contents.Union(new RectangleF(-50, -200, W + 100, F(top + 0.004 * S + 200)));

        // 3. Glass back
        using (SolidBrush gb = new SolidBrush(Color.FromArgb(85, 255, 255, 255))) g.FillPath(gb, outer);

        double fill = Fill(t), surf = SurfBase(t);

        // 4. Liquid (Strawberry Blue Sky gradient, fixed to the cup)
        if (fill > 0.001)
        {
            g.SetClip(inner);
            using (GraphicsPath liq = new GraphicsPath())
            {
                List<PointF> pts = new List<PointF>();
                double x0 = cx - topW / 2 - 5, x1 = cx + topW / 2 + 5;
                for (double x = x0; x <= x1; x += 4) pts.Add(new PointF(F(x), F(SurfY(x, t))));
                pts.Add(new PointF(F(x1), F(bottom + 5))); pts.Add(new PointF(F(x0), F(bottom + 5)));
                liq.AddPolygon(pts.ToArray());
                using (LinearGradientBrush lb = new LinearGradientBrush(new PointF(0, F(top - 1)), new PointF(0, F(bottom + 1)), Color.Black, Color.White))
                {
                    ColorBlend cb = new ColorBlend();
                    cb.Colors = new Color[] { Hex("#5fb8ee", 240), Hex("#a9d9f5", 240), Hex("#fff0f4", 240), Hex("#f58aa8", 240), Hex("#de3f6c", 245) };
                    cb.Positions = new float[] { 0f, .3f, .52f, .76f, 1f };
                    lb.InterpolationColors = cb;
                    g.FillPath(lb, liq);
                }
                // surface sheen
                using (Pen sp = new Pen(Color.FromArgb(150, 255, 255, 255), F(0.004 * S)))
                {
                    List<PointF> sl = new List<PointF>();
                    for (double x = x0; x <= x1; x += 4) sl.Add(new PointF(F(x), F(SurfY(x, t) + 0.003 * S)));
                    g.DrawLines(sp, sl.ToArray());
                }
            }
            // fizz bubbles
            double fizz = Clamp((t - 3.0) / 0.8, 0, 1);
            if (fizz > 0)
                using (Pen bp = new Pen(Color.FromArgb((int)(150 * fizz), 255, 255, 255), F(0.0015 * S)))
                    for (int i = 0; i < bubX.Length; i++)
                    {
                        double y = bottom - wall - ((bubPh[i] + t * bubSpd[i]) % cupH);
                        if (y < surf + 0.02 * S) continue;
                        double x = cx + bubX[i] * HalfW(y) + Math.Sin(t * 3 + i) * 0.003 * S;
                        g.DrawEllipse(bp, F(x - bubR[i]), F(y - bubR[i]), F(2 * bubR[i]), F(2 * bubR[i]));
                    }
            g.ResetClip();
        }

        // 5. Pearls
        g.Clip = contents;
        foreach (Pearl p in pearls)
        {
            double t0 = p.tl - p.fall;
            if (t < t0) continue;
            double x, y;
            if (t < p.tl)
            {
                double k = (t - t0) / p.fall;
                x = p.x0 + (p.tx - p.x0) * k;
                y = p.y0 + 0.5 * G * S * (t - t0) * (t - t0);
            }
            else
            {
                double dt = t - p.tl;
                x = p.tx;
                y = p.ty - 0.05 * S * Math.Exp(-6 * dt) * Math.Abs(Math.Sin(9 * dt));
                if (fill > 0.05) y -= Math.Max(0, Math.Sin(t * 2 + p.tx)) * 0.0015 * S * fill; // drift in the tea
            }
            DrawPearl(g, x, y, p.r, fill > 0.001 && y > surf);
        }

        // 6. Splash droplets
        foreach (Drop d in splash)
        {
            double dt = t - d.ts; if (dt < 0 || dt > d.life) continue;
            double ix = StreamX(d.ts), iy = SurfBase(d.ts);
            double x = ix + d.vx * dt, y = iy + d.vy * dt + 0.5 * G * 1.6 * S * dt * dt;
            if (y > SurfBase(t) + 0.004 * S) continue;
            int a = (int)(230 * (1 - dt / d.life));
            using (SolidBrush b = new SolidBrush(Hex("#fff3f6", a))) Circle(g, b, x, y, d.r);
        }

        // 7. Small popping boba dropping in and floating
        for (int i = 0; i < 6; i++)
        {
            double ts = 4.9 + i * 0.07; if (t < ts) continue;
            double x = cx + (i - 2.5) * 0.042 * S;
            double yFall = -0.02 * S + 0.5 * G * 2.5 * S * (t - ts) * (t - ts);
            double yFloat = SurfBase(t) + 0.012 * S + Math.Sin(t * 3 + i) * 0.004 * S;
            if (i == 2 && t > POP_UP) continue; // this one jumps out and pops
            DrawPopBoba(g, x, Math.Min(yFall, yFloat), 0.014 * S, 1, 215);
        }
        g.ResetClip();

        // 8. Pour stream
        if (t > POUR0 && t < POUR1 + 0.05)
        {
            double sx = StreamX(t);
            double w = 0.028 * S * Clamp((t - POUR0) / 0.15, 0, 1);
            double head = Math.Min(-10 + (t - POUR0) * 4.0 * S, SurfY(sx, t) + 0.01 * S);
            double tail = t < 4.75 ? -10 : -10 + EaseIn((t - 4.75) / 0.2) * (SurfBase(t) + 10);
            if (head > tail + 2 && w > 0.5)
            {
                using (LinearGradientBrush sb = new LinearGradientBrush(new PointF(F(sx - w / 2), 0), new PointF(F(sx + w / 2), 0), Color.Black, Color.White))
                {
                    ColorBlend cb = new ColorBlend();
                    cb.Colors = new Color[] { Hex("#f3c9d6", 245), Hex("#fff7fa", 250), Hex("#e9b3c6", 245) };
                    cb.Positions = new float[] { 0f, .35f, 1f };
                    sb.InterpolationColors = cb;
                    g.FillRectangle(sb, F(sx - w / 2), F(tail), F(w), F(head - tail));
                    Circle(g, sb, sx, head, w / 2);
                }
            }
        }

        // 9. Glass front: highlights, outline, rim
        using (SolidBrush hl = new SolidBrush(Color.FromArgb(105, 255, 255, 255)))
        using (GraphicsPath stripe = new GraphicsPath())
        {
            double y0 = top + 0.05 * S, y1 = bottom - 0.06 * S;
            double xa0 = cx - HalfW(y0) + 0.025 * S, xa1 = cx - HalfW(y1) + 0.025 * S;
            stripe.AddPolygon(new PointF[] { new PointF(F(xa0), F(y0)), new PointF(F(xa0 + 0.022 * S), F(y0)), new PointF(F(xa1 + 0.017 * S), F(y1)), new PointF(F(xa1), F(y1)) });
            g.FillPath(hl, stripe);
        }
        using (Pen op = new Pen(Color.FromArgb(70, 60, 35, 45), F(0.005 * S))) g.DrawPath(op, outer);
        using (Pen rp = new Pen(Color.FromArgb(95, 60, 35, 45), F(0.004 * S)))
            g.DrawEllipse(rp, F(cx - topW / 2), F(top - 0.016 * S), F(topW), F(0.032 * S));

        // 10. The big pop: one popping boba jumps out and bursts
        if (t > POP_UP)
        {
            double bx = cx - 0.5 * 0.042 * S;
            if (t < POP_AT)
            {
                double k = (t - POP_UP) / (POP_AT - POP_UP);
                double y = SurfBase(POP_UP) - EaseOut(k) * (SurfBase(POP_UP) - (top - 0.14 * S));
                double r = (0.014 + 0.026 * EaseOut(k)) * S;
                double sq = 1 + 0.12 * Clamp((k - 0.85) / 0.15, 0, 1);   // squash just before it pops
                DrawPopBoba(g, bx, y, r, sq, 235);
            }
            else
            {
                double cy = top - 0.14 * S, dt = t - POP_AT;
                if (dt < 0.3)
                {
                    double k = dt / 0.3;
                    double rr = (0.04 + 0.1 * EaseOut(k)) * S;
                    using (Pen ring = new Pen(Hex("#ff6b8f", (int)(210 * (1 - k))), F(0.012 * S * (1 - k) + 1)))
                        g.DrawEllipse(ring, F(bx - rr), F(cy - rr), F(2 * rr), F(2 * rr));
                }
                foreach (Drop d in burst)
                {
                    if (dt > d.life) continue;
                    double x = bx + d.vx * dt, y = cy + d.vy * dt + 0.5 * G * S * dt * dt;
                    int a = (int)(240 * (1 - EaseIn(dt / d.life)));
                    using (SolidBrush b = new SolidBrush(Hex("#ff3d6e", a))) Circle(g, b, x, y, d.r * (1 - 0.4 * dt / d.life));
                    using (SolidBrush h2 = new SolidBrush(Color.FromArgb(a * 160 / 255, 255, 255, 255))) Circle(g, h2, x - d.r * .3, y - d.r * .3, d.r * .3);
                }
            }
        }

        // 11. Optional text (social-media version)
        if (text)
        {
            using (StringFormat sf = new StringFormat())
            using (SolidBrush ink = new SolidBrush(Hex("#15110f", 255)))
            using (SolidBrush soft = new SolidBrush(Hex("#5a4b44", 255)))
            {
                sf.Alignment = StringAlignment.Center;
                string fam = "Segoe UI Black";
                using (Font f1 = new Font(fam, F(0.1 * W), FontStyle.Regular, GraphicsUnit.Pixel))
                {
                    string[] words = { "Sip.", "Chill.", "Repeat." };
                    for (int i = 0; i < 3; i++)
                        g.DrawString(words[i], f1, ink, new RectangleF(0, F(H * 0.58 + i * 0.115 * W), W, F(0.14 * W)), sf);
                }
                using (Font f2 = new Font("Segoe UI Semibold", F(0.038 * W), FontStyle.Regular, GraphicsUnit.Pixel))
                    g.DrawString("Bubble Tea · Salzburger Altstadt · @bobaandchill_sbg", f2, soft, new RectangleF(0, F(H * 0.58 + 0.38 * W), W, F(0.06 * W)), sf);
            }
        }
        contents.Dispose(); inner.Dispose(); outer.Dispose();
    }

    // Writes a seamless loop of dur seconds: the last xf seconds cross-fade into the start.
    public static void RenderLoop(BobaScene sc, string outDir, int fps, double dur, double xf)
    {
        Directory.CreateDirectory(outDir);
        int n = (int)Math.Round(dur * fps);
        for (int k = 0; k < n; k++)
        {
            double tau = k / (double)fps;
            using (Bitmap a = new Bitmap(sc.W, sc.H, PixelFormat.Format32bppArgb))
            {
                using (Graphics g = Graphics.FromImage(a)) sc.Draw(g, tau + xf);
                if (tau >= dur - xf)
                {
                    float mix = (float)((tau - (dur - xf)) / xf);
                    using (Bitmap b = new Bitmap(sc.W, sc.H, PixelFormat.Format32bppArgb))
                    {
                        using (Graphics gb = Graphics.FromImage(b)) sc.Draw(gb, tau - (dur - xf));
                        using (Graphics ga = Graphics.FromImage(a))
                        using (ImageAttributes ia = new ImageAttributes())
                        {
                            ColorMatrix cm = new ColorMatrix(); cm.Matrix33 = mix;
                            ia.SetColorMatrix(cm);
                            ga.DrawImage(b, new Rectangle(0, 0, sc.W, sc.H), 0, 0, sc.W, sc.H, GraphicsUnit.Pixel, ia);
                        }
                    }
                }
                a.Save(Path.Combine(outDir, string.Format("f{0:D4}.png", k)), ImageFormat.Png);
            }
        }
    }

    public static void Make(string kind, string outDir)
    {
        BobaScene sc;
        if (kind == "desktop") sc = new BobaScene(1280, 720, 720, 1280 * 0.70, 720 * 0.2, false);
        else if (kind == "mobile") sc = new BobaScene(720, 1280, 720, 360, 1280 * 0.1, false);
        else sc = new BobaScene(1080, 1920, 1080, 540, 1920 * 0.1, true);
        RenderLoop(sc, outDir, 30, 7.0, 0.6);
    }
}
