import React, {useEffect, useState} from "react";
import {Activity, BookOpen, CheckCircle2, Download, FileSpreadsheet, GraduationCap, RefreshCw, Save, ShieldCheck, Target, Users, AlertTriangle} from "lucide-react";

const API = "http://localhost:8000";
export default function App(){
  const [course,setCourse]=useState(null), [targets,setTargets]=useState(null), [results,setResults]=useState(null);
  const [busy,setBusy]=useState(false), [notice,setNotice]=useState("Connecting to the local API…");
  async function load(){
    try{
      const r=await fetch(`${API}/api/course`); if(!r.ok) throw new Error("API unavailable");
      const d=await r.json(); setCourse(d); setTargets(d.targets); setNotice("Demo environment ready");
      const rr=await fetch(`${API}/api/results`); setResults(await rr.json());
    }catch(e){setNotice("Start the FastAPI backend on port 8000, then refresh this page.");}
  }
  useEffect(()=>{load()},[]);
  const setCohort=(co,val)=>setTargets(t=>({...t,cohort_targets:{...t.cohort_targets,[co]:Number(val)}}));
  async function saveTargets(){
    setBusy(true);
    try{
      const r=await fetch(`${API}/api/targets`,{method:"PUT",headers:{"Content-Type":"application/json"},body:JSON.stringify(targets)});
      const d=await r.json(); if(!r.ok) throw new Error(d.detail||"Could not save targets");
      setNotice("Targets saved successfully.");
    }catch(e){setNotice(e.message)}finally{setBusy(false)}
  }
  async function calculate(){
    setBusy(true);
    try{const r=await fetch(`${API}/api/calculate`,{method:"POST"}); const d=await r.json(); if(!r.ok) throw new Error("Calculation failed"); setResults(d); setNotice("Attainment calculated using the displayed demo rules.");}
    catch(e){setNotice(e.message)}finally{setBusy(false)}
  }
  async function download(){
    const r=await fetch(`${API}/api/export`); if(!r.ok){setNotice("Export failed");return}
    const blob=await r.blob(), url=URL.createObjectURL(blob), a=document.createElement("a");
    a.href=url; a.download="CO_PO_Attainment_Demo.xlsx"; a.click(); URL.revokeObjectURL(url);
  }
  if(!course) return <main className="loading"><div className="brand-mark"><GraduationCap/></div><h2>CO–PO Attainment Portal</h2><p>{notice}</p><button onClick={load}>Retry connection</button></main>;
  const cos=course.cos;
  return <div className="app-shell">
    <aside className="sidebar">
      <div className="brand"><div className="brand-mark"><GraduationCap/></div><div><b>Attain<span>IQ</span></b><small>ACADEMIC ANALYTICS</small></div></div>
      <div className="nav-label">WORKSPACE</div>
      <div className="nav-item active"><Activity size={18}/> Overview</div>
      <div className="nav-item"><BookOpen size={18}/> Course setup</div>
      <div className="nav-item"><Target size={18}/> CO targets</div>
      <div className="nav-item"><FileSpreadsheet size={18}/> Assessments</div>
      <div className="nav-item"><ShieldCheck size={18}/> Validation</div>
      <div className="nav-label bottom-label">PROJECT DEMO</div>
      <div className="sidebar-note">Prototype environment<br/><b>Sample data only</b></div>
    </aside>
    <main className="main">
      <header className="topbar"><div><span className="crumb">Workspace / Courses / </span><b>{course.code}</b></div><div className="status"><i/> Local demo mode</div></header>
      <section className="page-head"><div><div className="eyebrow">COURSE ATTAINMENT WORKSPACE</div><h1>{course.name}</h1><p>{course.code} <span>•</span> {course.department} <span>•</span> {course.semester} {course.batch}</p></div><div className="faculty-chip"><div className="avatar">DF</div><div><b>{course.faculty}</b><small>Faculty in-charge</small></div></div></section>
      <div className="notice"><ShieldCheck size={17}/><span>{notice}</span></div>
      <section className="metrics">
        <div className="metric"><div className="metric-icon blue"><Users/></div><div><small>ENROLLED STUDENTS</small><strong>{course.student_count}</strong><em>Eligible demo roster</em></div></div>
        <div className="metric"><div className="metric-icon teal"><Target/></div><div><small>COURSE OUTCOMES</small><strong>{cos.length}</strong><em>Configured outcomes</em></div></div>
        <div className="metric"><div className="metric-icon purple"><Activity/></div><div><small>ASSESSMENT WEIGHTS</small><strong>60 / 30 / 10</strong><em>CIE • SEE • CES</em></div></div>
      </section>
      <section className="panel">
        <div className="panel-head"><div><div className="eyebrow">STEP 01 · CONFIGURATION</div><h2>Course outcomes & target settings</h2><p>Configure the score a student must achieve and the proportion of students expected to attain each CO.</p></div><button className="btn secondary" onClick={saveTargets} disabled={busy}><Save size={16}/> Save targets</button></div>
        <div className="target-global"><div><b>Student-level CO score threshold</b><small>Minimum weighted CO score required for one student to attain a CO.</small></div><div className="number-input"><input type="number" min="0" max="100" value={targets.student_score_threshold} onChange={e=>setTargets(t=>({...t,student_score_threshold:Number(e.target.value)}))}/><span>/ 100</span></div></div>
        <div className="co-grid">
          {cos.map(co=><div className="co-card" key={co.code}><div className="co-title"><span>{co.code}</span><b>Target achievement</b></div><p>{co.description}</p><label>Expected % of enrolled students</label><div className="range-row"><input type="range" min="0" max="100" value={targets.cohort_targets[co.code]} onChange={e=>setCohort(co.code,e.target.value)}/><div className="percent">{targets.cohort_targets[co.code]}<small>%</small></div></div></div>)}
        </div>
      </section>
      <section className="panel">
        <div className="panel-head"><div><div className="eyebrow">STEP 02 · CALCULATION</div><h2>Attainment calculation</h2><p>Run the calculation using the configured target settings and demonstration assessment data.</p></div><button className="btn primary" onClick={calculate} disabled={busy}><RefreshCw size={16}/> Calculate attainment</button></div>
        <div className="formula"><div><small>WEIGHTED CO SCORE</small><b>CIE × 60% <span>+</span> SEE × 30% <span>+</span> CES × 10%</b></div><div className="formula-divider"/><div><small>COURSE TARGET ACHIEVEMENT</small><b>Attained students <span>/</span> Eligible students × 100</b></div></div>
        <div className="results-head"><div><h3>CO target achievement</h3><p>Actual cohort attainment compared with teacher-configured targets.</p></div><button className="btn secondary" onClick={download}><Download size={16}/> Export six-sheet Excel</button></div>
        <div className="table-wrap"><table><thead><tr><th>Course outcome</th><th>Students attained</th><th>Actual attainment</th><th>Configured target</th><th>Result</th></tr></thead><tbody>
          {cos.map(co=>{const r=results?.summary?.[co.code];return <tr key={co.code}><td><b>{co.code}</b></td><td>{r?`${r.attained_students} / ${r.eligible_students}`:"—"}</td><td><div className="bar-cell"><div className="bar"><i style={{width:`${r?.actual_percent||0}%`}}/></div><b>{r?`${r.actual_percent}%`:"—"}</b></div></td><td>{targets.cohort_targets[co.code]}%</td><td>{r?(r.target_met?<span className="pill success"><CheckCircle2 size={13}/> Target met</span>:<span className="pill warning"><AlertTriangle size={13}/> Below target</span>):"Not calculated"}</td></tr>})}
        </tbody></table></div>
      </section>
      <section className="panel students-panel">
        <div className="panel-head"><div><div className="eyebrow">STEP 03 · STUDENT-LEVEL VIEW</div><h2>Individual CO scores</h2><p>Illustrative synthetic student records. Not actual institutional student data.</p></div></div>
        <div className="table-wrap"><table><thead><tr><th>USN</th><th>Student</th>{cos.map(c=><th key={c.code}>{c.code}</th>)}</tr></thead><tbody>{results?.students?.map(s=><tr key={s.usn}><td className="mono">{s.usn}</td><td>{s.name}</td>{cos.map(c=><td key={c.code}><span className={s.attained[c.code]?"score pass":"score fail"}>{s.scores[c.code]}</span></td>)}</tr>)}</tbody></table></div>
      </section>
      <div className="warning-box"><AlertTriangle size={18}/><div><b>SEE data requirement</b><p>CO-wise attainment requires CO-wise SEE marks or question-level marks with approved CO mapping. A file containing only USN and total SEE marks is insufficient; this demo uses CO-wise sample values.</p></div></div>
      <footer>CO–PO Attainment Portal <span>•</span> Minor Project MVP <span>•</span> Built for faculty workflow demonstration</footer>
    </main>
  </div>
}
