import os, json, urllib.request, urllib.parse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from xml.sax.saxutils import escape

USER = "axel4u"
OUT = Path("assets/metrics")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
def api(path):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "axel4u-profile"}
    if TOKEN:
        headers["Authorization"] = "Bearer " + TOKEN
    with urllib.request.urlopen(urllib.request.Request("https://api.github.com" + path, headers=headers), timeout=30) as response:
        return json.load(response)
def pages(path):
    result = []
    for page in range(1, 101):
        batch = api(path + ("&" if "?" in path else "?") + f"per_page=100&page={page}")
        result.extend(batch)
        if len(batch) < 100:
            return result
    raise RuntimeError("Pagination limit reached")
def txt(x,y,value,size=16,color="#d2e0e8"):
    return f'<text x="{x}" y="{y}" font-family="monospace" font-size="{size}" fill="{color}">{escape(str(value))}</text>'
def svg(title, height, body):
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="900" height="{height}" viewBox="0 0 900 {height}" role="img"><title>{escape(title)}</title><rect x="1" y="1" width="898" height="{height-2}" rx="10" fill="#080b12" stroke="#185449"/>{txt(24,34,title,19,"#00ff9c")}{body}</svg>'
def generate():
    profile = api("/users/" + USER)
    repos = [r for r in pages("/users/" + USER + "/repos?type=owner") if not r["private"] and not r["fork"] and r["name"] != USER]
    def languages(r):
        return api("/repos/" + USER + "/" + urllib.parse.quote(r["name"], safe="") + "/languages")
    totals = Counter()
    with ThreadPoolExecutor(max_workers=4) as pool:
        for counts in pool.map(languages, repos):
            totals.update(counts)
    events = api("/users/" + USER + "/events/public?per_page=100")
    events = [e for e in events if e.get("repo", {}).get("name") != USER + "/" + USER]
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d UTC")
    stats = [("PUBLIC REPOS",profile["public_repos"]),("FOLLOWERS",profile["followers"]),("PROJECT STARS",sum(r["stargazers_count"] for r in repos)),("PROJECT FORKS",sum(r["forks_count"] for r in repos))]
    body = ""
    for i,(label,value) in enumerate(stats):
        x = 24 + i*218
        body += f'<rect x="{x}" y="52" width="198" height="86" rx="6" fill="#10231f"/>' + txt(x+12,78,label,12,"#00e5ff") + txt(x+12,118,value,30,"#00ff9c")
    body += txt(24,164,"Public GitHub data // "+stamp,12)
    result = {"stats.svg":svg("01 // SYSTEM TELEMETRY",184,body)}
    top = totals.most_common(7)
    total = sum(totals.values())
    if len(totals)>7:
        top.append(("Other",total-sum(v for _,v in top)))
    body = ""
    for i,(name,value) in enumerate(top):
        y=62+i*32
        pct=100*value/total if total else 0
        body += txt(24,y+15,name,14) + f'<rect x="210" y="{y}" width="560" height="16" rx="3" fill="#10231f"/><rect x="210" y="{y}" width="{560*pct/100:.2f}" height="16" rx="3" fill="#00ff9c"/>' + txt(790,y+14,f"{pct:.1f}%",14,"#00e5ff")
    if not top:
        body += txt(24,78,"No language data available")
    h=max(120,90+32*len(top))
    body += txt(24,h-18,"Bytes in public non-fork project repositories; not skill proficiency.",12)
    result["languages.svg"]=svg("02 // LANGUAGE MATRIX",h,body)
    body=""
    labels={"PushEvent":"PUSH","PullRequestEvent":"PULL REQUEST","IssuesEvent":"ISSUE","CreateEvent":"CREATE","WatchEvent":"STAR","ForkEvent":"FORK"}
    for i,e in enumerate(events[:6]):
        y=68+i*32
        body += txt(24,y,e.get("created_at","")[:10],13,"#00e5ff")+txt(140,y,labels.get(e["type"],e["type"])[:22],13,"#00ff9c")+txt(340,y,e["repo"]["name"][:52],13)
    if not events:
        body += txt(24,72,"No recent public project events returned.")
    h=max(120,90+32*min(len(events),6))
    body += txt(24,h-18,"Recent public events (excluding profile automation) // "+stamp,12)
    result["activity.svg"]=svg("03 // ACTIVITY FEED",h,body)
    # Public event heatmap: bounded by the GitHub Events API, not the full contribution calendar.
    from datetime import timedelta
    today = datetime.now(timezone.utc).date()
    recent = pages("/users/" + USER + "/events/public")
    recent = [e for e in recent if e.get("repo", {}).get("name") != USER + "/" + USER]
    days = Counter(e["created_at"][:10] for e in recent)
    start = today - timedelta(days=83)
    body = ""
    palette = ["#10231f","#185449","#008764","#00c98a","#00ff9c"]
    for i in range(84):
        day = start + timedelta(days=i)
        n = days[day.isoformat()]
        x, y = 24+(i//7)*28, 55+(i%7)*22
        body += f'<rect x="{x}" y="{y}" width="20" height="17" rx="3" fill="{palette[min(n,4)]}"><title>{day}: {n} public events</title></rect>'
    body += txt(390,80,"PUBLIC EVENTS / LAST 84 DAYS",16,"#00e5ff")
    body += txt(390,110,sum(days[(start+timedelta(days=i)).isoformat()] for i in range(84)),30,"#00ff9c")
    body += txt(390,145,"Darker = fewer returned events",13)
    body += txt(24,235,"Events API is limited; empty cells may mean unavailable history.",12)
    result["heatmap.svg"] = svg("04 // PUBLIC ACTIVITY HEATMAP",252,body)
    counts = Counter(e["type"] for e in recent)
    achievements = [
        ("PROJECT BUILDER",len(repos),3,"public non-fork projects"),
        ("PUSH PROTOCOL",counts["PushEvent"],5,"recent public push events"),
        ("COLLABORATOR",counts["PullRequestEvent"],1,"recent public PR events"),
        ("MULTILINGUAL",len(totals),3,"languages in public projects"),
    ]
    body = ""
    for i,(label,value,target,detail) in enumerate(achievements):
        x,y = 24+(i%2)*435, 55+(i//2)*86
        unlocked = value >= target
        color = "#00ff9c" if unlocked else "#a5b9c7"
        body += f'<rect x="{x}" y="{y}" width="415" height="74" rx="6" fill="#10231f" stroke="{color}"/>'
        body += txt(x+12,y+23,label,15,color)+txt(x+12,y+44,f"{value}/{target} {detail}",12)
        body += txt(x+12,y+62,"UNLOCKED" if unlocked else "IN PROGRESS",11,color)
    body += txt(24,245,"Custom live milestones; event-based badges may change as history expires.",12)
    result["achievements.svg"] = svg("05 // ACHIEVEMENT PROTOCOL",262,body)
    # Public repository metadata only; never infer CI success from recent pushes.
    body = ""
    for i, project in enumerate(sorted(repos, key=lambda r: r["pushed_at"] or "", reverse=True)):
        y = 62 + i*64
        state = "ARCHIVED" if project["archived"] else "NOT ARCHIVED"
        body += txt(24,y,project["name"][:52],17,"#00ff9c")
        body += txt(24,y+22,f"Last push: {(project['pushed_at'] or 'unknown')[:10]} | {state}",14,"#00e5ff")
        body += txt(24,y+42,f"Stars: {project['stargazers_count']} | Forks: {project['forks_count']} | Open issues + PRs: {project['open_issues_count']}",13)
    if not repos:
        body += txt(24,72,"No public non-fork project repositories returned.")
    h = max(125,90+64*len(repos))
    body += txt(24,h-18,"Public metadata only; not a CI, security or code-quality assessment. "+stamp,12)
    result["repository-health.svg"] = svg("06 // REPOSITORY STATUS",h,body)
    OUT.mkdir(parents=True,exist_ok=True)
    for name,content in result.items():
        (OUT/name).write_text(content,encoding="utf-8")
if __name__ == "__main__":
    generate()
