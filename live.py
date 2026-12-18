"""Redraws activity-*.svg and stats-*.svg from live GitHub data. Run daily by .github/workflows/refresh.yml."""
import json, os, sys, urllib.request, datetime as dt
from xml.sax.saxutils import escape as e
USER = "iakashmall"
SKIP = ("daily-activity", "daily-activity-", "automation", "iakashmall")
TH = {'dark': dict(bg='#0d0809', card='#171012', line='#3a2227', fg='#f3e8e9', mut='#a8939a', off='#1d1416', s=['#4a0b14', '#75101f', '#a3172c', '#cf2b42'], acc='#e0485c', ink='#ff8a98'),
      'light': dict(bg='#fffafa', card='#fbf0f1', line='#e8cfd3', fg='#2a1216', mut='#7a5a61', off='#f3e4e6', s=['#e8a0aa', '#c94a5d', '#9b1b30', '#650a19'], acc='#8b1122', ink='#8b1122')}
LV = {'NONE': 0, 'FIRST_QUARTILE': 1, 'SECOND_QUARTILE': 2, 'THIRD_QUARTILE': 3, 'FOURTH_QUARTILE': 4}
def svg(h, t, body, label, extra=''):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="840" height="{h}" viewBox="0 0 840 {h}" role="img" aria-label="{e(label)}">
<style>text{{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}}
.p{{animation:pop .9s cubic-bezier(.22,1,.36,1) backwards}}.u{{animation:up 1s cubic-bezier(.22,1,.36,1) backwards}}
@keyframes pop{{0%{{opacity:0;transform:translateY(-14px)}}}}@keyframes up{{0%{{opacity:0;transform:translateY(14px)}}}}{extra}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>
<rect width="840" height="{h}" rx="12" fill="{t['bg']}"/>{body}</svg>'''
def tx(x, y, s, size, fill, x_=''): return f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" {x_}>{e(str(s))}</text>'
def d(cls, delay, inner): return f'<g class="{cls}" style="animation-delay:{delay:.2f}s">{inner}</g>'
def sq(x, y, w, fill, r=1.5): return f'<rect x="{x}" y="{y}" width="{w}" height="{w}" rx="{r}" fill="{fill}"/>'
def head(t, title, cmd): return sq(20, 20, 10, t['acc']) + tx(38, 30, title, 15, t['fg'], 'font-weight="700"') + tx(46 + len(title) * 9.1, 30, cmd, 12, t['mut'])

def fetch():
    tok = os.environ.get("GH_TOKEN")
    if not tok: return None
    q = """query($l:String!){user(login:$l){
      contributionsCollection{totalCommitContributions totalPullRequestContributions
        contributionCalendar{totalContributions weeks{contributionDays{date contributionLevel}}}}
      repositories(ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC,first:100){totalCount
        nodes{name languages(first:10,orderBy:{field:SIZE,direction:DESC}){edges{size node{name color}}}}}}}"""
    req = urllib.request.Request("https://api.github.com/graphql", json.dumps({"query": q, "variables": {"l": USER}}).encode(),
                                 {"Authorization": "bearer " + tok, "Content-Type": "application/json"})
    u = json.load(urllib.request.urlopen(req, timeout=30))["data"]["user"]
    cc = u["contributionsCollection"]; cal = cc["contributionCalendar"]
    days = [(x["date"], LV[x["contributionLevel"]]) for w in cal["weeks"] for x in w["contributionDays"]]
    langs = {}
    for r in u["repositories"]["nodes"]:
        if r["name"] in SKIP: continue
        if not r["languages"]["edges"]: continue
        ed = r["languages"]["edges"][0]  # main language of each project
        n = ed["node"]["name"]; langs.setdefault(n, [0, ed["node"]["color"] or "#888888"])[0] += 1
    repos = sum(1 for r in u["repositories"]["nodes"] if r["name"] not in SKIP)
    return dict(days=days, total=cal["totalContributions"], commits=cc["totalCommitContributions"],
                prs=cc["totalPullRequestContributions"], repos=repos, langs=langs)

def activity(t, th, data):
    days = data["days"]; start = dt.date.fromisoformat(days[0][0]); off = (start.weekday() + 1) % 7
    when = dt.date.fromisoformat(days[-1][0]).strftime('%d %b %Y')
    b = head(t, "activity", f"live · updated {when}"); last = None
    for i, (ds, lv) in enumerate(days):
        w, r = divmod(i + off, 7); x = 30 + w * 14.8; y = 66 + r * 14.8
        if w > 52: continue
        if r == 0 or i == 0:
            m = dt.date.fromisoformat(ds).strftime('%b')
            if m != last and 0 < w < 51: b += tx(x, 56, m, 10.5, t['mut'])
            last = m
        cell = sq(x, y, 11.5, t['off'] if lv == 0 else t['s'][lv - 1], 2)
        b += d('p', .2 + w * .04, f'<g class="wave" style="animation-delay:{w*.07+r*.03:.2f}s">{cell}</g>')
    return svg(186, t, b, "Contribution graph for the last year",
               '.wave{animation:wv 6s ease-in-out 3s infinite}@keyframes wv{0%,30%,100%{transform:none;opacity:1}15%{transform:translateY(-4px);opacity:.65}}')

def stats(t, th, data):
    b = head(t, "stats", "last 12 months · main language per project")
    nums = [(f"{data['total']:,}", "contributions"), (f"{data['commits']:,}", "commits"), (f"{data['prs']:,}", "pull requests"), (str(data['repos']), "public projects")]
    for k, (n, c) in enumerate(nums):
        x = 20 + k * 203
        b += d('u', .2 + k * .15, f'<rect x="{x}" y="46" width="191" height="62" rx="8" fill="{t["card"]}" stroke="{t["line"]}"/>' + tx(x + 14, 78, n, 24, t['ink'], 'font-weight="700"') + tx(x + 14, 98, c, 11, t['mut']))
    L = sorted(data["langs"].items(), key=lambda kv: -kv[1][0])[:6]; tot = sum(v[0] for _, v in L) or 1
    x = 20; W = 800
    b += f'<clipPath id="bar"><rect x="20" y="128" height="12" rx="6" width="{W}"><animate attributeName="width" from="0" to="{W}" dur="2s" begin=".6s" fill="freeze" calcMode="spline" keySplines=".22 1 .36 1" keyTimes="0;1"/></rect></clipPath><g clip-path="url(#bar)">'
    lab = ''; lx = 20
    for k, (n, (sz, col)) in enumerate(L):
        w = W * sz / tot; b += f'<rect x="{x:.1f}" y="128" width="{w+.5:.1f}" height="12" fill="{col}"/>'; x += w
        s = f"{n} · {sz}"
        lab += d('u', 1.2 + k * .12, f'<circle cx="{lx+5}" cy="{163}" r="5" fill="{col}"/>' + tx(lx + 15, 167, s, 11.5, t['fg'])); lx += 15 + len(s) * 7.2 + 22
    b += '</g>' + lab
    return svg(186, t, b, "Stats: " + ", ".join(f"{n} {c}" for n, c in nums))

def write(data, outdir="."):
    for th, t in TH.items():
        open(f"{outdir}/activity-{th}.svg", "w").write(activity(t, th, data))
        open(f"{outdir}/stats-{th}.svg", "w").write(stats(t, th, data))

if __name__ == "__main__":
    try: data = fetch()
    except Exception as ex: print("fetch failed, keeping old files:", ex); sys.exit(0)
    if not data: print("no GH_TOKEN, nothing to do"); sys.exit(0)
    write(data); print("updated", data["total"], "contributions")
