"""Premium VeriLit visual system: quiet editorial research workspace."""

CSS = """
<style>
:root {
  --vl-ink: #172437;
  --vl-muted: #66758a;
  --vl-canvas: #f4f6f9;
  --vl-paper: #ffffff;
  --vl-line: #e4e9f0;
  --vl-navy: #101d30;
  --vl-navy-2: #172a43;
  --vl-accent: #4c64d9;
  --vl-accent-soft: #edf0ff;
  --vl-teal: #137c72;
  --vl-teal-soft: #e8f6f3;
  --vl-amber: #a76a18;
  --vl-amber-soft: #fff5e4;
  --vl-red: #b44b4b;
  --vl-red-soft: #fff0ef;
}
html, body, [class*="css"] { font-family: Inter, ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif; }
.stApp { background: var(--vl-canvas); color: var(--vl-ink); }
[data-testid="stSidebar"] { background: linear-gradient(180deg, var(--vl-navy) 0%, #13243a 100%); border-right: 1px solid #263950; }
[data-testid="stSidebar"] * { color: #eaf0f8; }
[data-testid="stSidebar"] [data-testid="stRadio"] label { padding: .48rem .6rem; border-radius: 9px; }
[data-testid="stSidebar"] [data-testid="stRadio"] label:hover { background: rgba(255,255,255,.08); }
[data-testid="stSidebar"] [data-testid="stRadio"] input:checked + div { color: #fff; }
[data-testid="stSidebar"] hr { border-color: #2d4058; }
.block-container { max-width: 1320px; padding: 2rem 2.2rem 3rem; }
header[data-testid="stHeader"] { background: rgba(244,246,249,.82); }
h1, h2, h3 { color: var(--vl-ink); letter-spacing: -.035em; font-weight: 680; }
h1 { font-size: clamp(2rem, 3.2vw, 2.9rem); }
h2 { font-size: 1.55rem; }
h3 { font-size: 1.12rem; }
p, li { color: var(--vl-ink); line-height: 1.58; }
.verilit-brand { font-size: 1.52rem; font-weight: 780; letter-spacing: -.055em; color: #fff; }
.verilit-brand-mark { display:inline-flex; width:31px; height:31px; align-items:center; justify-content:center; border-radius:9px; margin-right:9px; background:linear-gradient(135deg,#7989f0,#5265d5); color:white; font-size:15px; font-weight:800; vertical-align:middle; }
.verilit-subtitle { color: #aebbd0; font-size: .78rem; margin-top: .18rem; letter-spacing: .035em; }
.verilit-shell-header { display:flex; align-items:center; justify-content:space-between; gap:18px; border-bottom:1px solid var(--vl-line); padding:0 0 19px; margin:0 0 27px; }
.verilit-shell-title { font-size:1.05rem; font-weight:720; letter-spacing:-.025em; color:var(--vl-ink); }
.verilit-shell-subtitle { color:var(--vl-muted); font-size:.78rem; margin-top:3px; }
.verilit-mode { display:inline-flex; align-items:center; gap:8px; border:1px solid var(--vl-line); background:white; color:var(--vl-ink); border-radius:999px; padding:7px 12px; font-size:11px; font-weight:800; letter-spacing:.08em; white-space:nowrap; }
.verilit-dot { height:7px; width:7px; border-radius:50%; background:var(--vl-teal); display:inline-block; }
.verilit-mode.demo .verilit-dot { background:var(--vl-amber); }
.verilit-kicker, .verilit-section-kicker { color:var(--vl-accent); font-size:11px; text-transform:uppercase; letter-spacing:.13em; font-weight:800; }
.verilit-muted { color:var(--vl-muted) !important; }
.verilit-card { background:var(--vl-paper); border:1px solid var(--vl-line); border-radius:15px; padding:17px 19px; box-shadow:0 3px 14px rgba(24,39,62,.035); margin-bottom:12px; }
.verilit-card-title { font-size:.94rem; font-weight:730; color:var(--vl-ink); margin-bottom:4px; }
.verilit-source { border:1px solid var(--vl-line); border-left:3px solid var(--vl-accent); border-radius:11px; padding:13px 15px; background:#fff; margin:9px 0; box-shadow:0 2px 9px rgba(24,39,62,.025); }
.verilit-evidence { border:1px solid #cfe7e1; border-left:3px solid var(--vl-teal); background:var(--vl-teal-soft); border-radius:10px; padding:13px 15px; margin:9px 0; }
.verilit-rejected { border:1px solid #f0d8d5; border-left:3px solid var(--vl-red); background:var(--vl-red-soft); border-radius:10px; padding:13px 15px; margin:9px 0; }
.verilit-quote { background:#f6f8fb; border:1px solid var(--vl-line); padding:12px 14px; border-radius:9px; margin-top:8px; }
.verilit-abstain { border:1px solid #f0d59f; background:var(--vl-amber-soft); color:#6f4b15; padding:16px 18px; border-radius:12px; }
.verilit-stat { background:white; border:1px solid var(--vl-line); border-radius:13px; padding:14px 16px; min-height:92px; }
.verilit-stat-label { color:var(--vl-muted); text-transform:uppercase; font-weight:760; letter-spacing:.09em; font-size:10px; }
.verilit-stat-value { font-size:1.65rem; color:var(--vl-ink); font-weight:770; letter-spacing:-.045em; margin-top:5px; }
.stButton > button, .stDownloadButton > button { border-radius:9px; border:1px solid #d9e0eb; font-weight:650; min-height:2.55rem; transition:all .16s ease; }
.stButton > button[kind="primary"] { background:var(--vl-accent); border-color:var(--vl-accent); color:white; }
.stButton > button:hover, .stDownloadButton > button:hover { border-color:var(--vl-accent); color:var(--vl-accent); transform:translateY(-1px); }
.stButton > button[kind="primary"]:hover { background:#3e55c8; color:white; }
.stTextArea textarea, .stTextInput input { border-radius:10px; border:1px solid #d8e0ea; background:#fff; }
.stTabs [data-baseweb="tab-list"] { gap:6px; border-bottom:1px solid var(--vl-line); }
.stTabs [data-baseweb="tab"] { border-radius:8px 8px 0 0; padding:10px 13px; }
.stTabs [aria-selected="true"] { color:var(--vl-accent); border-bottom:2px solid var(--vl-accent); }
[data-testid="stMetric"] { background:#fff; border:1px solid var(--vl-line); padding:13px 15px; border-radius:12px; box-shadow:0 2px 9px rgba(24,39,62,.025); }
[data-testid="stMetricLabel"] { color:var(--vl-muted); }
[data-testid="stMetricValue"] { color:var(--vl-ink); font-weight:760; }
[data-testid="stAlert"] { border-radius:11px; }
[data-testid="stExpander"] { border:1px solid var(--vl-line); border-radius:10px; background:#fff; }
code { color:#3146a7; }
@media (max-width: 760px) {
  .block-container { padding:1.1rem 1rem 2rem; }
  .verilit-shell-header { align-items:flex-start; flex-direction:column; }
  .verilit-shell-title { font-size:1rem; }
  .verilit-stat { min-height:78px; }
}
</style>
"""
