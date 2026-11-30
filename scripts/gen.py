"""Generate the animated SVG cards for the GitHub profile README.

Usage: GITHUB_TOKEN=... python scripts/gen.py   (writes assets/*.svg)
Animations are pure CSS inside the SVG, so they play inside GitHub's <img> tags.
Everything respects prefers-reduced-motion: the resting state is the final frame.
"""
import json, html, os, collections, urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent
MONO = "'JetBrains Mono','Cascadia Code',Consolas,'SFMono-Regular',Menlo,monospace"
CW = 0.6  # monospace char width in em (textLength forces it exactly)

# atherion.is-a.dev palette; the portfolio card uses it as is.
SITE = dict(bg="#050607", surface="#0e1113", line="#1c2124", ink="#e6ebe8", mute="#8b9a92",
            faint="#4b5854", accent="#4ef08a", accent2="#ffb454", danger="#ff4d4d")
# The README cards: near-monochrome, one light accent.
THEME = dict(SITE, surface="#0a0c0d", accent="#e6ebe8", chrome=False, dots=["#2a3134"] * 3, contrib="fill",
             ramp=["#0e1113", "#1f2427", "#353d41", "#66716c", "#d8ded9"])
LEVEL = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2, "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}
STATUS = {"OK": "accent", "WARN": "accent2", "FAIL": "danger", "SKIPPED": "faint", "DECLINED": "danger"}

esc = html.escape


class Svg:
    def __init__(self, w, h, T, t, loop=True):
        self.w, self.h, self.T, self.t, self.loop = w, h, T, t, loop
        self.css, self.body, self.n, self.defs = [], [], 0, []

    def kf(self, frames, ease="linear"):
        """frames: [(seconds, 'css decls', optional easing-to-next)]. Returns a class name."""
        self.n += 1
        name = f"k{self.n}"
        steps, prev = [], -1
        for f in frames:
            sec, decl = max(f[0], prev + .002), f[1]  # equal offsets get merged by browsers
            prev = sec
            e = f"animation-timing-function:{f[2]};" if len(f) > 2 else ""
            steps.append(f"{sec / self.T * 100:.3f}%{{{decl};{e}}}")
        count = "infinite" if self.loop else "1"
        self.css.append(f"@keyframes {name}{{{''.join(steps)}}}"
                        f".{name}{{animation:{name} {self.T}s {ease} {count} both}}")
        return name

    def add(self, s):
        self.body.append(s)

    def typed(self, x, y, text, size, color, start, cps=38, italic=False, weight=400, cursor=False):
        """Text that types itself in: a cover rect slides right in char-sized steps."""
        n = len(text)
        w = n * size * CW
        dur = n / cps
        self.n += 1
        cid = f"cl{self.n}"
        self.defs.append(f'<clipPath id="{cid}"><rect x="{x - 1}" y="{y - size}" width="{w + size}" height="{size * 1.45}"/></clipPath>')
        st = ' font-style="italic"' if italic else ""
        self.add(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" font-weight="{weight}"{st} '
                 f'textLength="{w:.1f}" lengthAdjust="spacing">{esc(text)}</text>')
        move = f"transform:translateX({w + size:.1f}px)"
        k = self.kf([(0, "transform:translateX(0)"), (start, "transform:translateX(0)", f"steps({n})"),
                     (start + dur, move), (self.T, move)])
        self.add(f'<g clip-path="url(#{cid})"><rect class="{k}" x="{x - 1}" y="{y - size}" width="{w + size}" '
                 f'height="{size * 1.45}" fill="{self.t["bg_text"]}"/></g>')
        if cursor:
            blink = self.kf([(0, "opacity:0"), (start + dur, "opacity:0"), (start + dur + .01, "opacity:1")]
                            + [(start + dur + .5 * i, f"opacity:{i % 2}") for i in range(2, int((self.T - start - dur) * 2) - 1)]
                            + [(self.T, "opacity:0")])
            self.add(f'<rect class="{blink}" x="{x + w + 3}" y="{y - size * .8}" width="{size * .55}" height="{size}" fill="{self.t["accent"]}"/>')
        return start + dur

    def render(self, title):
        css = (f"svg{{font-family:{MONO}}}" + "".join(self.css) +
               "@media (prefers-reduced-motion:reduce){*{animation:none!important}}")
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" viewBox="0 0 {self.w} {self.h}" '
                f'role="img" aria-label="{esc(title)}"><title>{esc(title)}</title>'
                f'<style>{css}</style><defs>{"".join(self.defs)}</defs>{"".join(self.body)}</svg>')


def card(s, t, x=0.5, y=0.5, w=None, h=None, fill=None):
    w = (w or s.w) - 1
    h = (h or s.h) - 1
    s.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{fill or t["surface"]}" stroke="{t["line"]}"/>')


def chrome_bar(s, t, x, y, w, label, colors=None):
    s.add(f'<line x1="{x}" y1="{y + 34}" x2="{x + w}" y2="{y + 34}" stroke="{t["line"]}"/>')
    for i, c in enumerate(colors or t.get("dots") or [t["danger"], t["accent2"], t["accent"]]):
        s.add(f'<circle cx="{x + 18 + i * 16}" cy="{y + 17}" r="5" fill="{c}" fill-opacity=".75"/>')
    s.add(f'<text x="{x + 76}" y="{y + 21}" font-size="11" fill="{t["faint"]}">{esc(label)}</text>')


# ---------------------------------------------------------------- header

def header(t):
    T = 16
    s = Svg(800, 206, T, t)
    card(s, t)
    t["bg_text"] = t["surface"]
    y0 = 0
    if t["chrome"]:
        chrome_bar(s, t, 0, 0, 800, "atherion@localhost — zsh")
        y0 = 34
    fade = s.kf([(0, "opacity:1"), (14.4, "opacity:1"), (15.2, "opacity:0"), (T, "opacity:0")])
    s.add(f'<g class="{fade}">')
    x = 32
    if t["chrome"]:
        s.add(f'<text x="{x}" y="{y0 + 36}" font-size="14" fill="{t["accent"]}">$</text>')
        end = s.typed(x + 18, y0 + 36, "cat ~/README.md", 14, t["mute"], .4, cps=16)
    else:
        s.add(f'<text x="{x}" y="{y0 + 36}" font-size="12" fill="{t["faint"]}" letter-spacing="2">LOSELESS02 / README</text>')
        end = .4
    end = s.typed(x, y0 + 76, "Нет ничего жесточе, чем убедить себя в том, что твои страдания имеют какой-то смысл.",
                  14, t["ink"], end + .5, cps=34, italic=True)
    end = s.typed(x, y0 + 104, "The cruelest thing a man can do is convince himself that his suffering has meaning.",
                  12.5, t["mute"], end + .4, cps=40, italic=True)
    show = s.kf([(0, "opacity:0"), (end + .3, "opacity:0"), (end + .9, "opacity:1"), (T, "opacity:1")])
    s.add(f'<g class="{show}"><text x="{x}" y="{y0 + 146}" font-size="13" fill="{t["mute"]}">contact '
          f'<tspan fill="{t["accent"]}">vet-physic0l@icloud.com</tspan></text></g>')
    blink = s.kf([(0, "opacity:0"), (end + 1, "opacity:0")] +
                 [(end + 1 + .5 * i, f"opacity:{(i + 1) % 2}", "steps(1,end)") for i in range(int((14.4 - end - 1) * 2))] + [(T, "opacity:0")])
    s.add(f'<rect class="{blink}" x="{x + 33 * 13 * CW + 8}" y="{y0 + 135}" width="7" height="14" fill="{t["accent"]}"/>')
    s.add("</g>")
    return s.render("Profile header: a quote typed out line by line")


# ---------------------------------------------------------------- stats

def streaks(days):
    longest = cur = 0
    for d in days:
        cur = cur + 1 if d["contributionCount"] > 0 else 0
        longest = max(longest, cur)
    current = 0
    for d in reversed(days):
        if d["contributionCount"] > 0:
            current += 1
        elif current or d is not days[-1]:  # today may still be empty
            break
    return longest, current


def stats(t, data):
    s = Svg(800, 132, 10, t, loop=False)
    card(s, t)
    tiles = [("public repos", data["repos"]), ("contributions · 1y", data["total"]),
             ("active days", data["active"]), ("longest streak", data["longest"])]
    pad, gap = 20, 12
    tw = (800 - 2 * pad - 3 * gap) / 4
    L = 40  # digit row height
    for i, (label, value) in enumerate(tiles):
        x = pad + i * (tw + gap)
        s.add(f'<rect x="{x:.1f}" y="18" width="{tw:.1f}" height="96" rx="8" fill="{t["bg"]}" stroke="{t["line"]}"/>')
        bar = s.kf([(0, "transform:scaleX(0)"), (.2 + i * .12, "transform:scaleX(0)", "cubic-bezier(.2,.8,.2,1)"),
                    (1.1 + i * .12, "transform:scaleX(1)"), (10, "transform:scaleX(1)")])
        s.add(f'<rect class="{bar}" style="transform-box:fill-box;transform-origin:left" x="{x + 14:.1f}" y="30" '
              f'width="28" height="3" rx="1.5" fill="{t["accent"]}"/>')
        s.add(f'<text x="{x + 14:.1f}" y="54" font-size="11" fill="{t["mute"]}" letter-spacing=".5">{esc(label.upper())}</text>')
        digits = str(value)
        s.n += 1
        cid = f"dc{s.n}"
        s.defs.append(f'<clipPath id="{cid}"><rect x="{x + 10:.1f}" y="62" width="{tw - 20:.1f}" height="{L}"/></clipPath>')
        s.add(f'<g clip-path="url(#{cid})">')
        for j, ch in enumerate(digits):
            d = int(ch)
            dx = x + 14 + j * 34 * CW
            end = f"transform:translateY(-{(10 + d) * L}px)"
            delay = .25 + i * .12 + j * .09
            roll = s.kf([(0, "transform:translateY(0)"), (delay, "transform:translateY(0)", "cubic-bezier(.16,1,.3,1)"),
                         (delay + 1.6, end), (10, end)])
            col = "".join(f'<text x="{dx:.1f}" y="{62 + 33 + k * L}" font-size="34" font-weight="700" fill="{t["ink"]}">{k % 10}</text>'
                          for k in range(20))
            s.add(f'<g class="{roll}">{col}</g>')
        s.add("</g>")
        if label.startswith("longest"):
            s.add(f'<text x="{x + 14 + len(digits) * 34 * CW + 6:.1f}" y="92" font-size="13" fill="{t["mute"]}">days</text>')
    return s.render(f"Stats: {data['repos']} public repos, {data['total']} contributions in the last year, "
                    f"{data['active']} active days, longest streak {data['longest']} days")


# ---------------------------------------------------------------- languages

def langs(t, items):
    s = Svg(800, 142, 10, t, loop=False)
    card(s, t)
    s.add(f'<text x="24" y="34" font-size="12" fill="{t["mute"]}" letter-spacing=".5">LANGUAGES · PUBLIC REPOS</text>')
    x, W = 24, 752
    s.defs.append(f'<clipPath id="bar"><rect x="{x}" y="48" width="{W}" height="10" rx="5"/></clipPath>')
    s.add(f'<rect x="{x}" y="48" width="{W}" height="10" rx="5" fill="{t["bg"]}"/><g clip-path="url(#bar)">')
    cx, at = x, .2
    for name, pct, color in items:
        w = W * pct / 100
        d = .25 + .5 * pct / 100 * 2
        k = s.kf([(0, "transform:scaleX(0)"), (at, "transform:scaleX(0)", "cubic-bezier(.2,.8,.2,1)"),
                  (at + d, "transform:scaleX(1)"), (10, "transform:scaleX(1)")])
        s.add(f'<rect class="{k}" style="transform-box:fill-box;transform-origin:left" x="{cx:.1f}" y="48" '
              f'width="{w + .6:.1f}" height="10" fill="{t["accent"]}" fill-opacity="{color}"/>')
        cx += w
        at += d * .6
    s.add("</g>")
    for i, (name, pct, color) in enumerate(items):
        col, row = i % 4, i // 4
        lx, ly = x + col * 188, 88 + row * 28
        k = s.kf([(0, "opacity:0;transform:translateY(6px)"), (.6 + i * .08, "opacity:0;transform:translateY(6px)", "ease-out"),
                  (1.0 + i * .08, "opacity:1;transform:translateY(0)"), (10, "opacity:1;transform:translateY(0)")])
        s.add(f'<g class="{k}"><circle cx="{lx + 5}" cy="{ly - 4}" r="5" fill="{t["accent"]}" fill-opacity="{max(color, .18)}"/>'
              f'<text x="{lx + 16}" y="{ly}" font-size="13" fill="{t["ink"]}">{esc(name)} '
              f'<tspan fill="{t["mute"]}">{pct:.1f}%</tspan></text></g>')
    return s.render("Languages across public repos: " + ", ".join(f"{n} {p:.1f}%" for n, p, _ in items))


# ---------------------------------------------------------------- contributions

def contrib(t, cal):
    T = 12
    s = Svg(800, 196, T, t)
    card(s, t)
    weeks = cal["weeks"]
    gx, gy, c, step = 46, 66, 11, 14
    s.add(f'<text x="24" y="32" font-size="13" fill="{t["ink"]}"><tspan font-weight="700">{cal["totalContributions"]}</tspan> '
          f'<tspan fill="{t["mute"]}">contributions in the last year</tspan></text>')
    last = None
    for wi, w in enumerate(weeks):
        m = date.fromisoformat(w["contributionDays"][0]["date"]).strftime("%b")
        if m != last and wi < len(weeks) - 2:
            nxt = next((j for j in range(wi + 1, len(weeks))
                        if date.fromisoformat(weeks[j]["contributionDays"][0]["date"]).strftime("%b") != m), 99)
            if nxt - wi >= 3:
                s.add(f'<text x="{gx + wi * step}" y="{gy - 8}" font-size="10" fill="{t["mute"]}">{m}</text>')
            last = m
    for r, lab in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        s.add(f'<text x="14" y="{gy + r * step + 9}" font-size="10" fill="{t["mute"]}">{lab}</text>')

    mode = t["contrib"]
    if mode == "fill":      # columns fill one by one, left to right
        delay = lambda wi, r: wi * .055
        frames = [(0, "opacity:0", "cubic-bezier(.4,0,.2,1)"), (.9, "opacity:1"), (9.4, "opacity:1", "ease-in"),
                  (10.4, "opacity:0"), (T, "opacity:0")]
    elif mode == "scan":    # a scan beam passes; cells flash white-hot then settle
        delay = lambda wi, r: wi * .06
        frames = [(0, "opacity:0;transform:scale(.2);filter:brightness(1)"),
                  (.12, "opacity:1;transform:scale(1.12);filter:brightness(1.7)"),
                  (.6, "opacity:1;transform:scale(1);filter:brightness(1)"),
                  (9.4, "opacity:1;transform:scale(1);filter:brightness(1)"),
                  (9.9, "opacity:0;transform:scale(.2);filter:brightness(1)"), (T, "opacity:0;transform:scale(.2)")]
    else:                   # ripple: diagonal wave from the bottom-left corner with a bounce
        delay = lambda wi, r: (wi + (6 - r)) * .045
        frames = [(0, "opacity:0;transform:translateY(-4px)", "cubic-bezier(.16,1,.3,1)"),
                  (.8, "opacity:1;transform:translateY(0)"),
                  (9.2, "opacity:1;transform:translateY(0)", "ease-in"),
                  (10, "opacity:0;transform:translateY(3px)"), (T, "opacity:0")]
    pop = s.kf(frames)
    s.css.append(f".{pop}{{transform-box:fill-box;transform-origin:center}}")
    base, cells = [], []
    for wi, w in enumerate(weeks):
        for d in w["contributionDays"]:
            r = date.fromisoformat(d["date"]).isoweekday() % 7
            x, y = gx + wi * step, gy + r * step
            base.append(f'<rect x="{x}" y="{y}" width="{c}" height="{c}" rx="2" fill="{t["ramp"][0]}" stroke="{t["line"]}" stroke-opacity=".5"/>')
            lv = LEVEL[d["contributionLevel"]]
            if lv:
                cells.append(f'<rect class="{pop}" style="animation-delay:{delay(wi, r):.3f}s" x="{x}" y="{y}" '
                             f'width="{c}" height="{c}" rx="2" fill="{t["ramp"][lv]}"/>')
    s.add("".join(base) + "".join(cells))
    if mode == "scan":
        span = len(weeks) * step
        beam = s.kf([(0, "transform:translateX(0);opacity:0"), (.05, "opacity:1"),
                     (len(weeks) * .06, f"transform:translateX({span}px);opacity:1"),
                     (len(weeks) * .06 + .3, f"transform:translateX({span}px);opacity:0"), (T, f"transform:translateX({span}px);opacity:0")])
        s.defs.append(f'<linearGradient id="beam" x1="0" x2="1"><stop offset="0" stop-color="{t["accent"]}" stop-opacity="0"/>'
                      f'<stop offset="1" stop-color="{t["accent"]}" stop-opacity=".55"/></linearGradient>')
        s.add(f'<g class="{beam}"><rect x="{gx - 40}" y="{gy - 4}" width="40" height="{7 * step + 6}" fill="url(#beam)"/>'
              f'<rect x="{gx - 1}" y="{gy - 4}" width="2" height="{7 * step + 6}" fill="{t["accent"]}"/></g>')
    ly = gy + 7 * step + 18
    s.add(f'<text x="{800 - 196}" y="{ly}" font-size="10" fill="{t["mute"]}">Less</text>')
    for i, col in enumerate(t["ramp"]):
        s.add(f'<rect x="{800 - 166 + i * step}" y="{ly - 9}" width="{c}" height="{c}" rx="2" fill="{col}"/>')
    s.add(f'<text x="{800 - 166 + 5 * step + 4}" y="{ly}" font-size="10" fill="{t["mute"]}">More</text>')
    return s.render(f"{cal['totalContributions']} contributions in the last year, animated contribution graph")


# ---------------------------------------------------------------- portfolio

BOOT = [("./atherion --init", None, None), ("loading identity", "OK", None),
        ("importing personality", "WARN", "deprecated"), ("checking sleep schedule", "FAIL", None),
        ("counting unfinished side projects", "WARN", "overflow"), ("requesting your data", "DECLINED", None),
        ("serving on :443", "OK", None)]


def portfolio(t):
    """A browser opens atherion.is-a.dev: URL types, page loads, boot log runs, wordmark lands."""
    site = dict(SITE)  # the site's own palette, whatever the README theme
    T = 15
    s = Svg(800, 420, T, t)
    card(s, t, fill=site["bg"])
    # browser chrome
    s.add(f'<rect x=".5" y=".5" width="799" height="44" rx="10" fill="{t["surface"]}"/>'
          f'<rect x=".5" y="22" width="799" height="22" fill="{t["surface"]}"/>'
          f'<line x1="0" y1="44.5" x2="800" y2="44.5" stroke="{t["line"]}"/>')
    for i, col in enumerate(t.get("dots") or [t["danger"], t["accent2"], t["accent"]]):
        s.add(f'<circle cx="{20 + i * 16}" cy="22" r="5" fill="{col}" fill-opacity=".75"/>')
    s.add(f'<rect x="80" y="10" width="560" height="24" rx="12" fill="{t["bg"]}" stroke="{t["line"]}"/>'
          f'<path d="M96 19.5h6v7h-6zM97.2 19.5v-2a1.8 1.8 0 0 1 3.6 0v2" fill="none" stroke="{t["mute"]}" stroke-width="1.2"/>')
    t["bg_text"] = t["bg"]
    end = s.typed(112, 26, "atherion.is-a.dev", 12, t["ink"], .5, cps=14)
    load = s.kf([(0, "transform:scaleX(0);opacity:1"), (end + .15, "transform:scaleX(0);opacity:1", "cubic-bezier(.4,0,.2,1)"),
                 (end + .9, "transform:scaleX(1);opacity:1"), (end + 1.2, "transform:scaleX(1);opacity:0"), (T, "transform:scaleX(1);opacity:0")])
    s.add(f'<rect class="{load}" style="transform-box:fill-box;transform-origin:left" x="0" y="43" width="800" height="2" fill="{site["accent"]}"/>')
    s.add(f'<g><rect x="666" y="10" width="118" height="24" rx="12" fill="{t["accent"]}"/>'
          f'<text x="725" y="26" font-size="12" font-weight="700" fill="{t["bg"]}" text-anchor="middle">open site ↗</text></g>')

    page = end + 1.0
    fade = s.kf([(0, "opacity:1"), (13.8, "opacity:1"), (14.5, "opacity:0"), (T, "opacity:0")])
    s.add(f'<g class="{fade}">')
    # faint grid backdrop like the site
    grid_in = s.kf([(0, "opacity:0"), (page, "opacity:0"), (page + .6, "opacity:1"), (T, "opacity:1")])
    s.defs.append(f'<pattern id="grid" width="24" height="24" patternUnits="userSpaceOnUse"><path d="M24 0H0V24" fill="none" '
                  f'stroke="{site["line"]}" stroke-width=".6"/></pattern>')
    s.add(f'<rect class="{grid_in}" x="1" y="46" width="798" height="372" rx="9" fill="url(#grid)" opacity=".7"/>')
    # terminal window
    tx, ty, tw, th = 150, 70, 500, 196
    win = s.kf([(0, "opacity:0;transform:translateY(10px)"), (page, "opacity:0;transform:translateY(10px)", "cubic-bezier(.2,.8,.2,1)"),
                (page + .5, "opacity:1;transform:translateY(0)"), (T, "opacity:1;transform:translateY(0)")])
    s.add(f'<g class="{win}"><rect x="{tx}" y="{ty}" width="{tw}" height="{th}" rx="8" fill="{site["surface"]}" stroke="{site["line"]}"/>')
    chrome_bar(s, site, tx, ty - 4, tw, "atherion@localhost — zsh", [site["danger"], site["accent2"], site["accent"]])
    s.add("</g>")
    site["bg_text"] = site["surface"]
    at = page + .6
    for i, (txt, status, note) in enumerate(BOOT):
        y = ty + 54 + i * 19
        tt = s.t
        s.t = site
        if status is None:
            s.add(f'<g class="{win}"><text x="{tx + 18}" y="{y}" font-size="12" fill="{site["accent"]}">$</text></g>')
            at = s.typed(tx + 32, y, txt, 12, site["mute"], at, cps=30)
        else:
            show = s.kf([(0, "opacity:0"), (at, "opacity:0"), (at + .05, "opacity:1"), (T, "opacity:1")])
            s.add(f'<text class="{show}" x="{tx + 18}" y="{y}" font-size="12" fill="{site["mute"]}">{esc(txt)}</text>')
            stx = tx + 18 + (len(txt) + 1) * 12 * CW
            tag = s.kf([(0, "opacity:0"), (at + .3, "opacity:0"), (at + .32, "opacity:1"), (T, "opacity:1")])
            extra = f' <tspan fill="{site["faint"]}">{esc(note)}</tspan>' if note else ""
            s.add(f'<text class="{tag}" x="{stx:.1f}" y="{y}" font-size="12" fill="{site["faint"]}">[ '
                  f'<tspan fill="{site[STATUS[status]]}">{status}</tspan> ]{extra}</text>')
            at += .42
        s.t = tt
    # wordmark with a short glitch, like the site's layered heading
    wy = 352
    for dx, col, kind in ((-3, site["danger"], 1), (3, site["accent"], 2), (0, site["ink"], 0)):
        if kind:
            g = s.kf([(0, "opacity:0;transform:translateX(0)"), (at + .1, "opacity:0;transform:translateX(0)"),
                      (at + .15, f"opacity:.85;transform:translateX({dx * 3}px)"), (at + .25, f"opacity:.85;transform:translateX({-dx * 2}px)"),
                      (at + .35, f"opacity:.85;transform:translateX({dx}px)"), (at + .55, "opacity:0;transform:translateX(0)"), (T, "opacity:0")])
        else:
            g = s.kf([(0, "opacity:0;transform:translateY(12px)"), (at + .1, "opacity:0;transform:translateY(12px)", "cubic-bezier(.16,1,.3,1)"),
                      (at + .7, "opacity:1;transform:translateY(0)"), (T, "opacity:1;transform:translateY(0)")])
        s.add(f'<text class="{g}" x="400" y="{wy}" font-size="72" font-weight="800" letter-spacing="-4" fill="{col}" '
              f'text-anchor="middle">Atherion</text>')
    sub = s.kf([(0, "opacity:0"), (at + .9, "opacity:0"), (at + 1.4, "opacity:1"), (T, "opacity:1")])
    s.add(f'<text class="{sub}" x="400" y="{wy + 36}" font-size="12" fill="{site["mute"]}" text-anchor="middle" letter-spacing="1">'
          f'things I made instead of sleeping →</text>')
    s.add("</g>")
    return s.render("atherion.is-a.dev: a browser window loads the portfolio site")


# ---------------------------------------------------------------- main

QUERY = """query($login: String!) { user(login: $login) {
  repositories(first: 100, ownerAffiliations: OWNER, privacy: PUBLIC) {
    totalCount nodes { isFork languages(first: 8) { edges { size node { name } } } } }
  contributionsCollection { contributionCalendar { totalContributions
    weeks { contributionDays { date contributionCount contributionLevel } } } } } }"""


def fetch(login, token):
    req = urllib.request.Request("https://api.github.com/graphql",
                                 data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
                                 headers={"Authorization": f"bearer {token}", "User-Agent": "profile-cards"})
    with urllib.request.urlopen(req, timeout=30) as r:
        body = json.load(r)
    if "errors" in body:
        raise SystemExit(body["errors"])
    return body["data"]["user"]


def main():
    user = fetch(os.environ.get("PROFILE_LOGIN", "Loseless02"), os.environ["GITHUB_TOKEN"])
    cal = user["contributionsCollection"]["contributionCalendar"]
    days = [d for w in cal["weeks"] for d in w["contributionDays"]]
    longest, _ = streaks(days)
    data = dict(repos=user["repositories"]["totalCount"], total=cal["totalContributions"],
                active=sum(d["contributionCount"] > 0 for d in days), longest=longest)

    size = collections.Counter()
    for r in user["repositories"]["nodes"]:
        if not r["isFork"]:
            for e in r["languages"]["edges"]:
                size[e["node"]["name"]] += e["size"]
    total = sum(size.values())
    items = [(n, v * 100 / total, op) for (n, v), op in zip(size.most_common(8), (1, .7, .5, .36, .26, .19, .14, .1))]

    out = ROOT.parent / "assets"
    out.mkdir(exist_ok=True)
    t = dict(THEME)
    files = {"header.svg": header(t), "stats.svg": stats(t, data), "langs.svg": langs(t, items),
             "contrib.svg": contrib(t, cal), "portfolio.svg": portfolio(t)}
    for fn, svg in files.items():
        (out / fn).write_text(svg, encoding="utf-8")
    print(data, {k: f"{len(v) // 1024}KB" for k, v in files.items()})


if __name__ == "__main__":
    main()
