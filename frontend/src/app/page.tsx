"use client";

import { useState } from "react";
import { motion } from "framer-motion";
import {
  Activity, ArrowUpRight, Bell, BookOpen, Check, ChevronRight, CircleHelp,
  Command, FileCheck2, Gauge, Hexagon, LayoutGrid, LineChart, LockKeyhole,
  Menu, MessageCircle, MoreHorizontal, Play, Radar, Settings2, ShieldCheck,
  Sparkles, Target, Users, Zap,
} from "lucide-react";

const navItems = [
  { icon: LayoutGrid, label: "Deck" },
  { icon: BookOpen, label: "Courses" },
  { icon: Radar, label: "Stress map" },
  { icon: LineChart, label: "Signals" },
];

type HeatTone = "good" | "warm" | "hot" | "cool";
const heatRows: Array<[string, HeatTone, HeatTone, HeatTone, HeatTone, HeatTone, HeatTone, HeatTone]> = [
  ["Binary search", "good", "good", "warm", "hot", "good", "cool", "good"],
  ["Graph traversal", "cool", "warm", "hot", "hot", "warm", "cool", "cool"],
  ["Memory safety", "good", "cool", "good", "cool", "good", "warm"],
  ["Complexity proof", "warm", "hot", "warm", "hot", "hot", "warm"],
  ["Edge conditions", "cool", "good", "warm", "good", "warm", "good"],
];

const assignments = [
  { name: "DSA / Searching under pressure", sub: "28 learners · rewritten 4h ago", status: "live", bars: [4, 13, 19, 12, 21, 26, 18] },
  { name: "OS / The deadlock room", sub: "41 learners · rubric locked", status: "review", bars: [20, 12, 17, 10, 14, 9, 12] },
  { name: "DBMS / Query the unknown", sub: "draft · no activity yet", status: "draft", bars: [5, 7, 4, 6, 3, 4, 2] },
] as const;

const feed = [
  { icon: Check, tone: "green", text: <><b>Professor Malik</b> approved the resilience brief</>, time: "02m" },
  { icon: Zap, tone: "orange", text: <><b>Stress pulse</b> found 3 brittle questions</>, time: "11m" },
  { icon: Users, tone: "blue", text: <><b>28 submissions</b> entered the review lane</>, time: "34m" },
  { icon: LockKeyhole, tone: "green", text: <><b>Vault check</b> passed with no leaks</>, time: "1h" },
];

export default function Home() {
  const [activeNav, setActiveNav] = useState("Deck");
  const [pulse, setPulse] = useState(false);
  const [notice, setNotice] = useState(false);

  return (
    <main className="deck">
      <div className="grain" />
      <div className="shell">
        <aside className="rail">
          <div className="brand-mark">IQ</div>
          <nav className="rail-nav" aria-label="Primary navigation">
            {navItems.map(({ icon: Icon, label }) => (
              <button key={label} className={`rail-btn ${activeNav === label ? "active" : ""}`} onClick={() => setActiveNav(label)} aria-label={label}>
                <Icon size={18} strokeWidth={1.6} />
              </button>
            ))}
          </nav>
          <div className="rail-spacer" />
          <button className="rail-btn" aria-label="Help"><CircleHelp size={18} strokeWidth={1.6} /></button>
          <button className="rail-btn" aria-label="Settings"><Settings2 size={18} strokeWidth={1.6} /></button>
          <div className="avatar">AM</div>
        </aside>

        <section className="workspace">
          <header className="topbar">
            <div className="eyebrow"><span className="live-dot" />Field console / Spring 2027</div>
            <div className="top-actions">
              <div className="pill">{activeNav} / Command view</div>
              <button className="icon-btn" onClick={() => setNotice(!notice)} aria-label="Notifications"><Bell size={16} />{notice && <span className="notification-pip" />}</button>
              <button className="icon-btn" aria-label="More"><MoreHorizontal size={17} /></button>
            </div>
          </header>

          <motion.section className="hero" initial={{ opacity: 0, y: 18 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: .7 }}>
            <div>
              <div className="eyebrow lime">Monday / 09:42:18 / All systems human</div>
              <h1>Make the<br /><em>hard</em> thing<br />visible.</h1>
              <p className="hero-copy">One living surface for the questions that matter, the patterns hiding underneath, and the people behind every submission.</p>
              <div className="hero-actions">
                <button className="primary-btn" onClick={() => setPulse(!pulse)}><Play size={13} fill="currentColor" style={{ verticalAlign: "-2px", marginRight: 7 }} />{pulse ? "Pulse running" : "Run a pulse"}</button>
                <button className="ghost-btn">Open field notes <ArrowUpRight size={13} style={{ verticalAlign: "-2px", marginLeft: 5 }} /></button>
              </div>
            </div>
            <div className="orbit-stage" aria-label="72 percent resilience score">
              <div className="orbit">
                <div className="planet" /><div className="planet two" />
                <div className="orbit-core"><div><div className="orbit-score">72</div><div className="orbit-label">resilience<br />index</div></div></div>
                <div className="orbit-tag">steady state</div>
              </div>
            </div>
          </motion.section>

          <section className="metrics">
            {[
              ["28", "active submissions", "+12.4%", "trend"],
              ["06", "questions in review", "needs eyes", "trend orange"],
              ["91%", "course coverage", "+8.2%", "trend"],
              ["04:18", "median review time", "-32 sec", "trend"],
            ].map(([value, label, meta, tone], index) => (
              <motion.div className="metric" key={label} whileHover={{ y: -5, borderColor: "rgba(216,255,84,.45)" }} transition={{ type: "spring", stiffness: 300 }}>
                <div className="eyebrow">0{index + 1} / metric</div><div className="value">{value}</div><div className={`meta ${tone}`}>{meta} <span style={{ color: "#69736c" }}>— {label}</span></div>
              </motion.div>
            ))}
          </section>

          <div className="section-head"><div><div className="eyebrow lime">The current assignment</div><h2>DSA / Searching under pressure</h2></div><p>ASSIGNMENT_042 / LIVE</p></div>
          <section className="panel panel-tall" style={{ marginBottom: 12 }}>
            <div className="scanline" />
            <div className="panel-title"><h3>Lifecycle / the shape of the work</h3><span>6 checkpoints · 1 active</span></div>
            <div className="lifecycle">
              {[["01", "draft", "done"], ["02", "indexed", "done"], ["03", "stress test", "done"], ["04", "rewrite", "current"], ["05", "approve", ""], ["06", "publish", ""]].map(([num, label, state]) => (
                <motion.div className={`life-node ${state}`} key={label} whileHover={{ scale: 1.05 }}><div className="life-dot">{state === "done" ? <Check size={13} /> : num}</div><span>{label}</span></motion.div>
              ))}
            </div>
            <div style={{ marginTop: 60 }} className="section-head"><div><div className="eyebrow">Question behaviour / 05 clusters</div><h2>Pressure map</h2></div><p>CLICK A CELL TO INSPECT</p></div>
            <div className="heatmap">
              <div className="head" /><>{["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map(day => <div className="head" key={day}>{day}</div>)}</>
              {heatRows.flatMap(row => [<div className="row-label" key={`${row[0]}-label`}>{row[0]}</div>, ...row.slice(1).map((tone, index) => <motion.div key={`${row[0]}-${index}`} className={`heat ${tone}`} whileHover={{ scale: 1.2 }}>{tone === "hot" ? "!" : tone === "good" ? "✓" : "·"}</motion.div>)] )}
            </div>
            <div className="legend"><span><i style={{ background: "var(--lime)" }} />stable</span><span><i style={{ background: "#ffbb4a" }} />watch</span><span><i style={{ background: "var(--orange)" }} />pressure</span><span><i style={{ background: "var(--cyan)" }} />quiet</span></div>
          </section>

          <section className="main-grid">
            <div className="panel">
              <div className="panel-title"><h3>Signal stream</h3><span><span className="live-dot" /> updating live</span></div>
              <div className="feed">{feed.map(({ icon: Icon, tone, text, time }) => <motion.div className="feed-item" key={time} initial={{ opacity: 0, x: -8 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: .2 }}><div className={`feed-icon ${tone}`}><Icon size={12} strokeWidth={2.5} /></div><div className="feed-text">{text}</div><div className="feed-time">{time}</div></motion.div>)}</div>
              <div className="signal"><div className="eyebrow">Ambient activity / last 60 min</div><div className="signal-line">{Array.from({ length: 30 }, (_, i) => <i key={i} style={{ animationDelay: `${(i % 8) * -.13}s` }} />)}</div></div>
            </div>
            <div className="panel quote"><div className="eyebrow" style={{ color: "rgba(9,11,14,.62)" }}>Field note / 014</div><p>“A good question does not hide the answer. It makes the thinking impossible to fake.”</p><footer><span>— the assessment room</span><span><MessageCircle size={11} style={{ verticalAlign: "-2px" }} /> 12</span></footer></div>
          </section>

          <section className="bottom-grid">
            <div className="panel"><div className="panel-title"><h3>Assignments in orbit</h3><span>view all <ChevronRight size={12} style={{ verticalAlign: "-2px" }} /></span></div>{assignments.map(({ name, sub, status, bars }) => <div className="assignment-row" key={name}><div><div className="assignment-name">{name}</div><div className="assignment-sub">{sub}</div></div><div style={{ display: "flex", alignItems: "center", gap: 16 }}><div className="spark">{bars.map((height, i) => <i key={i} style={{ height }} />)}</div><span className={`status ${status}`}>{status}</span></div></div>)}</div>
            <div className="panel" style={{ background: "linear-gradient(135deg, rgba(156,125,255,.15), rgba(84,229,255,.05))" }}><div className="panel-title"><h3>Room temperature</h3><span>human signal</span></div><div style={{ display: "flex", alignItems: "end", gap: 16, margin: "30px 0" }}><div style={{ font: "600 70px/.8 Space Grotesk", letterSpacing: "-.09em" }}>74°</div><div style={{ color: "var(--cyan)", font: "11px DM Mono", lineHeight: 1.4 }}>focused<br />but not frozen</div></div><div className="eyebrow">A soft indicator of attention across the cohort</div><div style={{ height: 6, background: "rgba(255,255,255,.09)", marginTop: 17, position: "relative" }}><div style={{ width: "74%", height: "100%", background: "linear-gradient(90deg, var(--violet), var(--cyan))", boxShadow: "0 0 18px var(--cyan)" }} /><div style={{ position: "absolute", left: "74%", top: -5, width: 16, height: 16, background: "var(--paper)", transform: "rotate(45deg)" }} /></div><div style={{ display: "flex", justifyContent: "space-between", marginTop: 11, color: "var(--muted)", font: "9px DM Mono" }}><span>quiet</span><span>curious</span><span>electric</span></div></div>
          </section>

          <div className="ticker"><div className="ticker-track"><span>NO BLACK BOXES</span><span>✳</span><span>NO EMPTY SIGNALS</span><span>✳</span><span>PEOPLE OVER PANELS</span><span>✳</span><span>NO BLACK BOXES</span><span>✳</span><span>NO EMPTY SIGNALS</span><span>✳</span><span>PEOPLE OVER PANELS</span><span>✳</span></div></div>
        </section>
      </div>
    </main>
  );
}
