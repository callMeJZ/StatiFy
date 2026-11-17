import { Icon, type IconName } from "../Icons";
import { Crown, MemberPortrait, ResearchSketch, Scribble, teamMembers } from "./LandingArtwork";

export function AccessLink({ quick = false }: { quick?: boolean }) {
  return <a className={`landing-button ${quick ? "landing-button-outline" : "landing-button-primary"}`} href={quick ? "#/quick-analyzer" : "#/login"}><Icon name={quick ? "chart" : "user"} size={20} /><span>{quick ? "Try the Quick Analyzer" : "Login to Your Workspace"}</span><span aria-hidden="true">→</span></a>;
}

export function HeroSection() {
  return <section id="home" className="landing-hero landing-container" aria-labelledby="landing-title">
    <div className="landing-hero-portrait hero-portrait-left"><MemberPortrait member={0} decorative /><span className="hand-note">Analyze<br />without limits! <span aria-hidden="true">↗</span></span></div>
    <div className="landing-hero-copy"><p className="landing-eyebrow">BIG QUESTIONS. BRIGHTER ANSWERS.</p><h1 id="landing-title">Turn your data<br />into real <em>insights!</em><Crown /></h1><Scribble /><p className="landing-hero-lead">StatiFy is a web-based statistical data analysis and reporting tool designed for researchers.</p><p className="landing-hero-description">Import your dataset, get the right analysis, visualize results, and generate professional reports — all in one place.</p><div className="landing-hero-ctas"><div><AccessLink /><p>Save datasets, manage projects, and access your analysis history.</p></div><div><AccessLink quick /><p>Analyze your dataset without creating an account.</p></div></div></div>
    <div className="landing-hero-portrait hero-portrait-right"><MemberPortrait member={2} decorative /><span className="hand-note">Data for a<br />brighter tomorrow. <span aria-hidden="true">✧</span></span></div>
    <span className="landing-hero-star" aria-hidden="true">✧</span><span className="landing-hero-caption">Your next discovery starts here <span aria-hidden="true">↘</span></span>
  </section>;
}

const features: { icon: IconName; title: string; copy: string; color: string }[] = [
  { icon: "database", title: "Easy Data Import", copy: "Upload CSV or Excel files, or manually enter your data.", color: "purple" },
  { icon: "search", title: "Smart Analysis Recommendations", copy: "Get suggested statistical tests based on your variables and data type.", color: "lime" },
  { icon: "chart", title: "Interactive Results", copy: "View clear tables, charts, and interpretations.", color: "pink" },
  { icon: "file", title: "Generate Reports", copy: "Create and download professional reports for your research.", color: "blue" },
];

export function FeatureCard({ icon, title, copy, color }: typeof features[number]) {
  return <article className={`landing-feature-card accent-${color}`}><span className="landing-feature-icon"><Icon name={icon} size={27} /></span><h3>{title}</h3><p>{copy}</p></article>;
}

export function FeaturesSection() {
  return <section id="features" className="landing-container landing-features" aria-labelledby="features-heading"><h2 id="features-heading" className="sr-only">Made for every stage of your research</h2><div className="landing-feature-grid">{features.map((feature) => <FeatureCard key={feature.title} {...feature} />)}</div></section>;
}

const steps: { icon: IconName; title: string; copy: string }[] = [
  { icon: "upload", title: "Upload or Enter Data", copy: "Import a CSV/Excel file or input your dataset manually." },
  { icon: "grid", title: "Preview & Classify", copy: "Check data, set variable types, and identify missing or invalid values." },
  { icon: "chart", title: "Run Analysis", copy: "Get appropriate statistical test recommendations and run your analysis." },
  { icon: "file", title: "View Results", copy: "Visualize tables, charts, and interpretations." },
  { icon: "upload", title: "Generate Report", copy: "Export and share your findings." },
];

export function HowItWorks() {
  return <section id="how-it-works" className="landing-workflow" aria-labelledby="how-heading"><div className="landing-container landing-workflow-inner"><div className="landing-section-label"><span aria-hidden="true">✧</span><h2 id="how-heading">How it works</h2><Scribble /></div><ol className="landing-steps">{steps.map((step, index) => <li key={step.title}><div className="landing-step-icon"><Icon name={step.icon} size={25} /><span>{index + 1}</span></div><h3>{step.title}</h3><p>{step.copy}</p></li>)}</ol><div className="landing-workflow-note hand-note">Statistical<br />analysis made<br /><strong>simple.</strong><Scribble /></div></div></section>;
}

const tools: { icon: IconName; title: string; copy: string; color: string }[] = [
  { icon: "database", title: "Data Management", copy: "Import, edit, and organize your research data.", color: "purple" },
  { icon: "grid", title: "Variable Classification", copy: "Automatic classification with manual corrections.", color: "purple" },
  { icon: "chart", title: "Statistical Analysis", copy: "Descriptive and inferential tests with validation.", color: "blue" },
  { icon: "spark", title: "Visualizations", copy: "See the patterns in clear charts and tables.", color: "blue" },
  { icon: "search", title: "Analysis Recommendations", copy: "Choose a test that fits your variables and data.", color: "pink" },
  { icon: "file", title: "Professional Reports", copy: "Bring your findings together in a research report.", color: "lime" },
];

export function ResearchFeatures() {
  return <section className="landing-container landing-research" aria-labelledby="research-heading"><div className="landing-research-intro"><h2 id="research-heading">Everything you need<br />for your <em>research.</em></h2><p>From data preparation to statistical analysis and professional reporting, StatiFy helps you work smarter and faster.</p><ResearchSketch /></div><div className="landing-research-content"><div className="landing-research-note"><MemberPortrait member={4} decorative /><span className="hand-note">Your research partner.<span aria-hidden="true"> ♡</span></span></div><div className="landing-tool-grid">{tools.map((tool) => <article key={tool.title} className={`landing-tool-tile accent-${tool.color}`}><span className="landing-feature-icon"><Icon name={tool.icon} size={23} /></span><div><h3>{tool.title}</h3><p>{tool.copy}</p></div></article>)}</div></div></section>;
}

export function AccessModeCard({ quick = false }: { quick?: boolean }) {
  const items = quick ? ["Analyze your dataset without an account", "Upload CSV or Excel files", "Get instant analysis recommendations", "View and download your results"] : ["Save datasets and projects", "Access your analysis history", "Generate and manage reports", "Full system features"];
  return <article className={`landing-access-card ${quick ? "access-quick" : "access-workspace"}`}><div className="landing-access-copy"><p className="landing-eyebrow">{quick ? "A LITTLE CURIOUS?" : "READY FOR YOUR NEXT CHAPTER?"}</p><h3>{quick ? <>For Quick and<br /><em>Easy Analysis</em></> : <>For Researchers<br />Who Want to <em>Go Further</em></>}</h3><ul>{items.map((item) => <li key={item}><Icon name="check" size={14} />{item}</li>)}</ul><AccessLink quick={quick} />{quick && <p className="landing-availability">Guest results are temporary and won’t be saved as a project.</p>}</div><MemberPortrait member={quick ? 1 : 3} className="landing-access-portrait" decorative /><Crown /></article>;
}

export function AccessModes() {
  return <section className="landing-container landing-access" aria-labelledby="access-heading"><h2 id="access-heading" className="sr-only">Choose how you want to use StatiFy</h2><AccessModeCard /><AccessModeCard quick /></section>;
}

export function TeamCard({ member }: { member: number }) {
  const person = teamMembers[member];
  return <article className={`landing-team-card accent-${person.color}`}><MemberPortrait member={member} /><div className="landing-team-label"><span aria-hidden="true" /><div><h3>{person.name}</h3><p>{person.role}</p></div></div></article>;
}

export function TeamSection() {
  return <section id="about" className="landing-container landing-team" aria-labelledby="team-heading"><div className="landing-team-heading"><h2 id="team-heading">Meet the Team <Crown /></h2><p>Five perspectives. One shared goal.<br />Helping researchers turn data into real-world impact.</p></div><div className="landing-team-grid">{teamMembers.map((person, member) => <TeamCard key={person.name} member={member} />)}</div></section>;
}
