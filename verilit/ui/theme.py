"""Central VeriLit visual theme."""

CSS = """
<style>
:root {
  --canvas: #F4F3EF;
  --surface: #FFFFFF;
  --ink: #17212B;
  --sidebar: #111A25;
  --accent: #465FDB;
  --verified: #147A6E;
  --caution: #A96C20;
  --rejected: #B44743;
  --border: #E5E3DC;
  --secondary: #68727D;
}
.stApp { background: var(--canvas); color: var(--ink); }
[data-testid="stSidebar"] { background: var(--sidebar); }
[data-testid="stSidebar"] * { color: #F7F8FA; }
[data-testid="stSidebar"] hr { border-color: #263343; }
.block-container { max-width: 1180px; padding-top: 2rem; }
h1, h2, h3 { color: var(--ink); letter-spacing: -0.02em; }
.verilit-shell-header {
  display:flex; align-items:flex-end; justify-content:space-between;
  border-bottom:1px solid var(--border); padding:0 0 18px 0; margin-bottom:22px;
}
.verilit-brand { font-size:24px; font-weight:760; letter-spacing:-0.03em; }
.verilit-subtitle { color:var(--secondary); font-size:13px; margin-top:2px; }
.verilit-mode {
  border:1px solid var(--border); background:white; border-radius:6px;
  padding:7px 10px; font-size:12px; font-weight:700; letter-spacing:.04em;
}
.verilit-section-kicker { color:var(--secondary); font-size:12px; text-transform:uppercase; letter-spacing:.08em; }
.verilit-source { border-left:3px solid var(--accent); padding:10px 14px; background:white; margin-bottom:10px; }
.verilit-evidence { border-left:3px solid var(--verified); background:#F7FBFA; padding:14px 16px; margin:8px 0; }
.verilit-rejected { border-left:3px solid var(--rejected); background:#FFF8F7; padding:14px 16px; }
.verilit-quote { background:#F7F8F5; border:1px solid var(--border); padding:12px 14px; border-radius:4px; }
.verilit-abstain { border:1px solid #E3C99E; background:#FFF9EE; padding:16px; border-radius:6px; }
.verilit-muted { color:var(--secondary); }
.verilit-table td, .verilit-table th { padding:8px 10px; border-bottom:1px solid var(--border); }
@media (max-width: 760px) {
  .block-container { padding-left:1rem; padding-right:1rem; }
  .verilit-shell-header { align-items:flex-start; gap:12px; }
}
</style>
"""
