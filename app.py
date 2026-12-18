import random
import sqlite3
from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse

DB_PATH = Path("santa_start.db")
BASE_URL = "https://secret-santa-xmzj.onrender.com"

WHEEL_NAMES = [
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

ACTIVE_LINKS = {
    "rajesh": "79efedcd27",
    "madhu bhushan": "ebfe3aa50e",
}

DEFAULT_MATCHES = {
    "rajesh": "manoj",
    "madhu bhushan": "Bhanu",
}

app = FastAPI()


def get_conn():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


@app.on_event("startup")
def init_db():
    with get_conn() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS participants (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                employee TEXT UNIQUE NOT NULL,
                token TEXT UNIQUE NOT NULL,
                has_spun INTEGER NOT NULL DEFAULT 0,
                picked_name TEXT
            )
        """)
        # Keep only the 2 active links in the table and set their default matches.
        conn.execute(
            "DELETE FROM participants WHERE employee NOT IN ('rajesh', 'madhu bhushan')"
        )
        for employee, token in ACTIVE_LINKS.items():
            default_match = DEFAULT_MATCHES[employee]
            conn.execute(
                """
                INSERT INTO participants (employee, token, has_spun, picked_name)
                VALUES (?, ?, 0, ?)
                ON CONFLICT(employee) DO UPDATE SET
                    token = excluded.token,
                    has_spun = 0,
                    picked_name = excluded.picked_name
                """,
                (employee, token, default_match),
            )


@app.get("/links", response_class=HTMLResponse)
def list_links():
    items = []
    for employee, token in ACTIVE_LINKS.items():
        url = f"{BASE_URL}/spin/{token}"
        items.append(f"<li><strong>{employee}</strong>: <a href='{url}'>{url}</a></li>")
    return f"<html><body style='font-family:sans-serif;background:#0f172a;color:#f8fafc;padding:24px'><h2>Active Links</h2><ul>{''.join(items)}</ul></body></html>"


@app.get("/admin-matches", response_class=HTMLResponse)
def admin_matches():
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT employee, has_spun, picked_name FROM participants ORDER BY id ASC"
        ).fetchall()

    rows_html = "".join(
        f"<tr><td>{r['employee']}</td><td>{'Spun' if r['has_spun'] else 'Ready'}</td><td>{r['picked_name'] or '-'}</td></tr>"
        for r in rows
    )
    return f"""<!DOCTYPE html>
<html>
<head><meta charset="UTF-8" /><title>Admin Matches</title></head>
<body style="font-family:sans-serif;background:#0f172a;color:#f8fafc;padding:24px">
  <h2>Admin Matches</h2>
  <table border="1" cellpadding="10" cellspacing="0" style="border-collapse:collapse;background:#1e293b;border-color:#334155">
    <tr><th>Employee</th><th>Status</th><th>Match</th></tr>
    {rows_html}
  </table>
</body>
</html>"""


@app.get("/api/names")
def api_names():
    return {"names": WHEEL_NAMES}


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
      max-width: 440px;
      width: 100%;
    }}
    .wheel-wrap {{
      position: relative;
      width: 340px;
      height: 340px;
      margin: 20px auto;
    }}
    .pointer {{
      position: absolute;
      top: -12px;
      left: 50%;
      transform: translateX(-50%);
      border-left: 14px solid transparent;
      border-right: 14px solid transparent;
      border-top: 26px solid #ef4444;
      z-index: 10;
    }}
    canvas {{
      width: 340px;
      height: 340px;
      border-radius: 50%;
      transition: transform 4.2s cubic-bezier(0.15, 0.85, 0.2, 1);
    }}
    button {{
      background: #16a34a;
      color: #fff;
      border: none;
      padding: 12px 24px;
      font-size: 16px;
      font-weight: 600;
      border-radius: 10px;
      cursor: pointer;
      width: 100%;
    }}
    button:disabled {{ background: #475569; cursor: not-allowed; }}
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
    .muted {{ color: #94a3b8; font-size: 14px; }}
  </style>
</head>
<body>
  <div class="card">
    <h2 id="title">Secret Santa Wheel</h2>
    <p id="subtitle" class="muted">Checking your invite...</p>
    <div class="wheel-wrap">
      <div class="pointer"></div>
      <canvas id="wheel" width="340" height="340"></canvas>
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
      ctx.clearRect(0, 0, 340, 340);
      ctx.save();
      ctx.translate(170, 170);
      ctx.rotate((rotationDeg * Math.PI) / 180);
      for (let i = 0; i < n; i++) {{
        const start = i * arc;
        ctx.beginPath();
        ctx.moveTo(0, 0);
        ctx.arc(0, 0, 165, start, start + arc);
        ctx.fillStyle = COLORS[i % COLORS.length];
        ctx.fill();
        ctx.strokeStyle = "#0f172a";
        ctx.lineWidth = 1.5;
        ctx.stroke();

        ctx.save();
        ctx.rotate(start + arc / 2);
        ctx.fillStyle = "#fff";
        ctx.font = "bold 10px sans-serif";
        ctx.textAlign = "right";
        ctx.fillText(String(names[i]).slice(0, 14), 153, 3);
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
      subtitle.textContent = alreadySpun ? "You already used your one spin." : "Your match is locked in!";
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
        fetch("/api/names"),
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
        subtitle.textContent = "You get ONE spin to reveal your Secret Santa match.";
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

        chosen = DEFAULT_MATCHES.get(row["employee"]) or row["picked_name"] or random.choice(WHEEL_NAMES)
        conn.execute(
            "UPDATE participants SET has_spun = 1, picked_name = ? WHERE id = ?",
            (chosen, row["id"]),
        )
        return {"ok": True, "picked_name": chosen}
