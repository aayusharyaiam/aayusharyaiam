"""Draw assets/github-streak.svg from GitHub's own contribution calendar."""
import datetime as dt
import json
import os
import pathlib
import urllib.request

BG, BORDER, FG, MUTED, ACCENT = "#1a1b27", "#303445", "#c0caf5", "#9aa5ce", "#36BCF7"


def query(text, **variables):
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": text, "variables": variables}).encode(),
        headers={"Authorization": "Bearer " + os.environ["GH_TOKEN"],
                 "Content-Type": "application/json", "User-Agent": "ProfileWidgets"})
    with urllib.request.urlopen(request, timeout=40) as response:
        data = json.load(response)
    if data.get("errors") or not data.get("data", {}).get("user"):
        raise RuntimeError(f"GitHub did not return contributions: {data.get('errors')}")
    return data["data"]["user"]


def load_days(login, today):
    """Contributions per day since the account was created, one request per year."""
    created = query("query($login:String!){user(login:$login){createdAt}}", login=login)["createdAt"]
    days = {}
    for year in range(int(created[:4]), today.year + 1):
        user = query(
            """query($login:String!,$from:DateTime!,$to:DateTime!){user(login:$login){
              contributionsCollection(from:$from,to:$to){contributionCalendar{
                weeks{contributionDays{date contributionCount}}}}}}""",
            login=login, **{"from": f"{year}-01-01T00:00:00Z", "to": f"{year}-12-31T23:59:59Z"})
        for week in user["contributionsCollection"]["contributionCalendar"]["weeks"]:
            for day in week["contributionDays"]:
                date = dt.date.fromisoformat(day["date"])
                if created[:10] <= day["date"] and (date <= today or day["contributionCount"]):
                    days[date] = day["contributionCount"]
    return days


def streaks(days, today):
    """Return (current, longest) as lists of dates. An empty today doesn't end a
    streak: the day isn't over yet."""
    runs, run = [], []
    for date in sorted(days):
        if days[date]:
            run.append(date)
        elif run:
            runs.append(run)
            run = []
    if run:
        runs.append(run)
    current = runs[-1] if runs and runs[-1][-1] >= today - dt.timedelta(days=1) else []
    return current, max(reversed(runs), key=len, default=[])


def label(run, today):
    if not run:
        return "No active streak"
    def show(date):
        return f"{date:%b} {date.day}" + ("" if date.year == today.year else f", {date.year}")
    return show(run[0]) if len(run) == 1 else f"{show(run[0])} – {show(run[-1])}"


def draw(days, today):
    current, longest = streaks(days, today)
    def text(x, y, value, size, fill, weight=400):
        return (f'<text x="{x}" y="{y}" font-family="Arial,Helvetica,sans-serif" font-size="{size}" '
                f'font-weight="{weight}" text-anchor="middle" fill="{fill}">{value}</text>')
    plural = lambda run: "day" if len(run) == 1 else "days"
    aria = f"Current streak: {len(current)} {plural(current)}. Longest streak: {len(longest)} {plural(longest)}."
    first = min(days)
    return "\n".join([
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 780 195" width="780" height="195" role="img" aria-label="{aria}">',
        f'<rect x=".5" y=".5" width="779" height="194" rx="12" fill="{BG}" stroke="{BORDER}"/>',
        f'<path d="M260 32V163M520 32V163" stroke="{BORDER}"/>',
        text(130, 88, f"{sum(days.values()):,}", 32, FG, 700),
        text(130, 122, "Total contributions", 15, FG),
        text(130, 148, f"Since {first:%b} {first.year}", 12, MUTED),
        f'<circle cx="390" cy="74" r="42" fill="none" stroke="{ACCENT}" stroke-width="5"/>',
        text(390, 85, len(current), 32, FG, 700),
        text(390, 142, "Current streak", 15, ACCENT, 700),
        text(390, 166, label(current, today), 12, MUTED),
        text(650, 88, len(longest), 32, FG, 700),
        text(650, 122, "Longest streak", 15, FG),
        text(650, 148, label(longest, today), 12, MUTED),
        "</svg>", ""])


if __name__ == "__main__":
    now = dt.datetime.now(dt.timezone.utc).date()
    target = pathlib.Path("assets/github-streak.svg")
    target.parent.mkdir(exist_ok=True)
    target.write_text(draw(load_days(os.environ["PROFILE_USERNAME"], now), now), encoding="utf-8")
