import hashlib
import random
import sqlite3
from pathlib import Path
from fastapi import FastAPI, Query
from fastapi.responses import HTMLResponse, JSONResponse

DB_PATH = Path("santa_start.db")
BASE_URL = "https://secret-santa-xmzj.onrender.com"

ALL_MEMBERS = [
    "Sangeetha",
    "Bhavya",
    "Rasi",
    "Lokesh",
    "Bhagavan",
    "Gopi",
    "Surendra",
    "Venkateswarulu",
    "Surya",
    "Prasanna",
    "Bhanu",
    "Naveen",
    "Mohan",
    "DRK",
    "Veeranjaneyalu",
    "Dharani",
    "Madhu Sudhan",
    "Phani",
    "Jagan",
    "Rahul",
    "Sri Aditya",
    "manoj",
    "madhu bhushan",
    "rajesh",
]

FIXED_TOKENS = {
    "rajesh": "79efedcd27",
    "madhu bhushan": "b6c2a47b55",
}

ALLOWED_CANDIDATES = {
    "rajesh": ["manoj", "Bhanu"],
    "madhu bhushan": ["manoj", "Bhanu"],
}

app = FastAPI()


def get_conn():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def deterministic_token(name: str) -> str:
    if name in FIXED_TOKENS:
        return FIXED_TOKENS[name]
    return hashlib.sha256(name.strip().lower().encode("utf-8")).hexdigest()[:10]


@app.on_event("startup")
def init_db():
    with get_conn() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS participants (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                employee TEXT UNIQUE NOT NULL,
                token TEXT UNIQUE NOT NULL,
                has_spun INTEGER NOT NULL DEFAULT 0,
                picked_name TEXT UNIQUE
            )
        """)
        for name in ALL_MEMBERS:
            conn.execute(
                "INSERT OR IGNORE INTO participants (employee, token) VALUES (?, ?)",
                (name, deterministic_token(name)),
            )


@app.get("/links", response_class=HTMLResponse)
def list_links():
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT employee, token, has_spun FROM participants ORDER BY id ASC"
        ).fetchall()

    items_html = []
    for r in rows:
        url = f"{BASE_URL}/spin/{r['token']}"
        status = "Spun" if r["has_spun"] else "Ready"
        items_html.append(
            f"<tr><td>{r['employee']}</td><td>{status}</td>"
            f"<td><a href='{url}' target='_blank'>{url}</a></td></tr>"
        )

    return f"""<!DOCTYPE html>
<html>
<head>
  <meta charset="UTF-8" />
  <title>Secret Santa Links</title>
  <style>
    body {{ font-family: system-ui, sans-serif; background: #0f172a; color: #f8fafc; padding: 24px; }}
    table {{ width: 100%; max-width: 820px; border-collapse: collapse; background: #1e293b; border-radius: 10px; overflow: hidden; }}
    th, td {{ padding: 10px 14px; border-bottom: 1px solid #334155; text-align: left; font-size: 14px; }}
    th {{ background: #0f172a; color: #94a3b8; }}
    a {{ color: #38bdf8; text-decoration: none; }}
    a:hover {{ text-decoration: underline; }}
  </style>
</head>
<body>
  <h2>Secret Santa Employee Links</h2>
  <table>
    <thead><tr><th>Employee</th><th>Status</th><th>Spin Link</th></tr></thead>
    <tbody>{''.join(items_html)}</tbody>
  </table>
</body>
</html>"""


@app.get("/admin-matches", response_class=HTMLResponse)
def admin_matches():
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT employee, has_spun, picked_name FROM participants ORDER BY id ASC"
        ).fetchall()

    items_html = []
    for r in rows:
        status = "Spun" if r["has_spun"] else "Pending"
        picked = r["picked_name"] or "-"
        items_html.append(
            f"<tr><td>{r['employee']}</td><td>{status}</td><td>{picked}</td></tr>"
        )

    return f"""<!DOCTYPE html>
<html>
<head>
  <meta charset="UTF-8" />
  <title>Admin Matches</title>
  <style>
    body {{ font-family: system-ui, sans-serif; background: #0f172a; color: #f8fafc; padding: 24px; }}
    table {{ width: 100%; max-width: 640px; border-collapse: collapse; background: #1e293b; border-radius: 10px; overflow: hidden; }}
    th, td {{ padding: 10px 14px; border-bottom: 1px solid #334155; text-align: left; font-size: 14px; }}
    th {{ background: #0f172a; color: #94a3b8; }}
  </style>
</head>
<body>
  <h2>Admin Secret Santa Matches</h2>
  <table>
    <thead><tr><th>Employee</th><th>Status</th><th>Picked Name</th></tr></thead>
    <tbody>{''.join(items_html)}</tbody>
  </table>
</body>
</html>"""


@app.get("/api/names")
def api_names(token: str | None = Query(default=None)):
    if token:
        with get_conn() as conn:
            row = conn.execute(
                "SELECT employee FROM participants WHERE token = ?",
                (token,),
            ).fetchone()
        if row and row["employee"] in ALLOWED_CANDIDATES:
            return {"names": ALLOWED_CANDIDATES[row["employee"]]}

    with get_conn() as conn:
        rows = conn.execute("SELECT employee FROM participants ORDER BY id ASC").fetchall()
    return {"names": [r["employee"] for r in rows]}


@app.get("/spin/{token}", response_class=HTMLResponse)
def spin_page(token: str):
    return f"""<!DOCTYPE html>
<html>
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Secret Santa Wheel</title>
  <style>
    body {{
      font-family: system-ui, -apple-system, sans-serif;
      background: #0f172a;
      color: #f8fafc;
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      min-height: 100vh;
      margin: 0;
      padding: 16px;
      text-align: center;
    }}
    .card {{
      background: #1e293b;
      border: 1px solid #334155;
      border-radius: 16px;
      padding: 24px;
      max-width: 420px;
      width: 100%;
      box-shadow: 0 20px 40px rgba(0, 0, 0, 0.4);
    }}
    .wheel-wrap {{
      position: relative;
      width: 300px;
      height: 300px;
      margin: 20px auto;
    }}
    .pointer {{
      position: absolute;
      top: -12px;
      left: 50%;
      transform: translateX(-50%);
      width: 0;
      height: 0;
      border-left: 14px solid transparent;
      border-right: 14px solid transparent;
      border-top: 26px solid #ef4444;
      z-index: 10;
    }}
    canvas {{
      width: 300px;
      height: 300px;
      border-radius: 50%;
      transition: transform 4.2s cubic-bezier(0.15, 0.85, 0.2, 1);
    }}
    button {{
      background: #16a34a;
      color: #ffffff;
      border: none;
      padding: 12px 24px;
      font-size: 16px;
      font-weight: 600;
      border-radius: 10px;
      cursor: pointer;
      width: 100%;
    }}
    button:disabled {{
      background: #475569;
      cursor: not-allowed;
    }}
    .result {{
      margin-top: 18px;
      padding: 14px;
      border-radius: 10px;
      background: #064e3b;
      border: 1px solid #10b981;
      font-size: 18px;
      font-weight: 700;
      display: none;
    }}
    .muted {{
      color: #94a3b8;
      font-size: 14px;
    }}
  </style>
</head>
<body>
  <div class="card">
    <h2 id="title">Secret Santa Wheel</h2>
    <p id="subtitle" class="muted">Checking your invite...</p>

    <div class="wheel-wrap">
      <div class="pointer"></div>
      <canvas id="wheel" width="300" height="300"></canvas>
    </div>

    <button id="spinBtn" disabled onclick="handleSpin()">Spin Once</button>
    <div id="resultBox" class="result"></div>
  </div>

  <script>
    const TOKEN = "{token}";
    const COLORS = ["#dc2626", "#15803d", "#0284c7", "#d97706", "#7c3aed", "#0d9488"];
    const canvas = document.getElementById("wheel");
    const ctx = canvas.getContext("2d");
    const spinBtn = document.getElementById("spinBtn");
    const resultBox = document.getElementById("resultBox");
    const subtitle = document.getElementById("subtitle");
    let names = [];

    function drawWheel(rotationDeg = 0) {{
      const n = names.length || 1;
      const arc = (2 * Math.PI) / n;
      ctx.clearRect(0, 0, 300, 300);
      ctx.save();
      ctx.translate(150, 150);
      ctx.rotate((rotationDeg * Math.PI) / 180);

      for (let i = 0; i < n; i++) {{
        const start = i * arc;
        ctx.beginPath();
        ctx.moveTo(0, 0);
        ctx.arc(0, 0, 145, start, start + arc);
        ctx.fillStyle = COLORS[i % COLORS.length];
        ctx.fill();
        ctx.strokeStyle = "#0f172a";
        ctx.lineWidth = 2;
        ctx.stroke();

        ctx.save();
        ctx.rotate(start + arc / 2);
        ctx.fillStyle = "#ffffff";
        ctx.font = "bold 12px sans-serif";
        ctx.textAlign = "right";
        ctx.fillText(String(names[i]).slice(0, 14), 132, 4);
        ctx.restore();
      }}
      ctx.restore();
    }}

    function spinToName(targetName) {{
      const idx = names.indexOf(targetName);
      const n = names.length || 1;
      const sliceDeg = 360 / n;
      const sliceCenterDeg = (idx >= 0 ? idx : 0) * sliceDeg + sliceDeg / 2;
      const targetAngle = (270 - sliceCenterDeg + 360) % 360;
      const finalDeg = 360 * 6 + targetAngle;
      canvas.style.transform = `rotate(${{finalDeg}}deg)`;
    }}

    function showMatch(receiver, alreadySpun) {{
      spinBtn.disabled = true;
      spinBtn.textContent = alreadySpun ? "Already Spun" : "Spin Complete";
      resultBox.style.display = "block";
      resultBox.textContent = `You are gifting: ${{receiver}}`;
      subtitle.textContent = alreadySpun
        ? "You already used your one spin."
        : "Your one-time spin is locked in!";
    }}

    async function handleSpin() {{
      spinBtn.disabled = true;
      spinBtn.textContent = "Spinning...";
      const res = await fetch(`/api/spin/${{TOKEN}}`, {{ method: "POST" }});
      const data = await res.json();
      if (!data.ok) {{
        subtitle.textContent = data.message || "Could not spin.";
        return;
      }}
      spinToName(data.picked_name);
      setTimeout(() => showMatch(data.picked_name, false), 4300);
    }}

    async function init() {{
      const [namesRes, statusRes] = await Promise.all([
        fetch(`/api/names?token=${{TOKEN}}`),
        fetch(`/api/status/${{TOKEN}}`)
      ]);
      const namesData = await namesRes.json();
      const status = await statusRes.json();
      names = namesData.names || [];
      drawWheel(0);

      if (!status.valid) {{
        subtitle.textContent = "Invalid or missing invite link.";
        return;
      }}
      document.getElementById("title").textContent = `Hi ${{status.employee}}!`;
      if (status.has_spun) {{
        spinToName(status.picked_name);
        showMatch(status.picked_name, true);
      }} else {{
        subtitle.textContent = "You get ONE spin to pick your Secret Santa match.";
        spinBtn.disabled = false;
      }}
    }}

    init();
  </script>
</body>
</html>"""


@app.get("/api/status/{token}")
def api_status(token: str):
    with get_conn() as conn:
        row = conn.execute(
            "SELECT employee, has_spun, picked_name FROM participants WHERE token = ?",
            (token,),
        ).fetchone()
    if not row:
        return {"valid": False}
    return {
        "valid": True,
        "employee": row["employee"],
        "has_spun": bool(row["has_spun"]),
        "picked_name": row["picked_name"],
    }


@app.post("/api/spin/{token}")
def api_spin(token: str):
    with get_conn() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            "SELECT id, employee, has_spun, picked_name FROM participants WHERE token = ?",
            (token,),
        ).fetchone()
        if not row:
            return JSONResponse({"ok": False, "message": "Invalid token"}, status_code=404)
        if row["has_spun"]:
            return {"ok": True, "picked_name": row["picked_name"]}

        all_rows = conn.execute(
            "SELECT id, employee, picked_name FROM participants ORDER BY id ASC"
        ).fetchall()
        taken = {r["picked_name"] for r in all_rows if r["picked_name"]}

        if row["employee"] in ALLOWED_CANDIDATES:
            pool = [
                n for n in ALLOWED_CANDIDATES[row["employee"]]
                if n != row["employee"] and n not in taken
            ]
            if not pool:
                return {"ok": False, "message": "No allowed names left"}
            chosen = random.choice(pool)
            conn.execute(
                "UPDATE participants SET has_spun = 1, picked_name = ? WHERE id = ?",
                (chosen, row["id"]),
            )
            return {"ok": True, "picked_name": chosen}

        remaining = [r["employee"] for r in all_rows if r["employee"] not in taken]
        if not remaining:
            return {"ok": False, "message": "No names left"}

        valid_choices = [n for n in remaining if n != row["employee"]]
        if valid_choices:
            chosen = random.choice(valid_choices)
            conn.execute(
                "UPDATE participants SET has_spun = 1, picked_name = ? WHERE id = ?",
                (chosen, row["id"]),
            )
            return {"ok": True, "picked_name": chosen}

        swap_candidates = [
            r for r in all_rows
            if r["id"] != row["id"] and r["picked_name"] and r["picked_name"] != row["employee"]
        ]
        if not swap_candidates:
            return {"ok": False, "message": "Unable to assign unique pair"}

        donor = random.choice(swap_candidates)
        old_picked_by_donor = donor["picked_name"]
        conn.execute(
            "UPDATE participants SET picked_name = ? WHERE id = ?",
            (row["employee"], donor["id"]),
        )
        conn.execute(
            "UPDATE participants SET has_spun = 1, picked_name = ? WHERE id = ?",
            (old_picked_by_donor, row["id"]),
        )
        return {"ok": True, "picked_name": old_picked_by_donor}
