import type { CSSProperties } from "react";
import logo from "../../branding/Statify Logo.webp";
import portraits from "../../branding/landing/landing-reference.webp";
import paulinePortrait from "../../branding/landing/Pauline.webp";
import judePortrait from "../../branding/landing/Jude.webp";
import benedictPortrait from "../../branding/landing/Benedict.webp";
import jessaPortrait from "../../branding/landing/Jessa.webp";
import theresaPortrait from "../../branding/landing/Theresa.webp";

// The remaining x coordinates select portrait tiles in the supplied mockup.
type TeamMember = { name: string; role: string; x: number; color: string; description: string; image?: string };
export const teamMembers: TeamMember[] = [
  { name: "Pauline Ceballos", role: "Project Manager", x: 42, color: "lime", description: "Researcher with long dark hair resting her cheek on her hand", image: paulinePortrait },
  { name: "Benedict Abania", role: "Frontend Developer", x: 348, color: "red", description: "Researcher with dark hair resting their chin on a hand beside interface sketches", image: benedictPortrait },
  { name: "Theresa Marilao", role: "Research Documentation", x: 655, color: "pink", description: "Researcher holding a pen and looking upward", image: theresaPortrait },
  { name: "Jessa Coronado", role: "Data Integration", x: 501, color: "purple", description: "Smiling researcher with long dark hair beside data pipeline sketches", image: jessaPortrait },
  { name: "Jude Appelido", role: "Backend Developer", x: 195, color: "blue", description: "Smiling researcher giving a thumbs-up", image: judePortrait },
];

export function BrandLogo() {
  return <span className="landing-logo"><img src={logo} alt="StatiFy" width="1774" height="887" /></span>;
}

export function MemberPortrait({ member, className = "", decorative = false }: { member: number; className?: string; decorative?: boolean }) {
  const person = teamMembers[member];
  return <span className={`member-portrait portrait-${person.color} ${person.image ? "is-original" : ""} ${className}`} style={{ "--portrait-x": `${-person.x / 138 * 100}%` } as CSSProperties}>
    <img src={person.image ?? portraits} alt={decorative ? "" : `${person.description} — ${person.name}`} width={person.image ? undefined : 844} height={person.image ? undefined : 1864} loading="lazy" />
  </span>;
}

export function Scribble({ className = "" }: { className?: string }) {
  return <svg className={`landing-scribble ${className}`} viewBox="0 0 300 32" fill="none" aria-hidden="true"><path d="M4 24C85 7 181 6 258 5L207 20L294 16" stroke="currentColor" strokeWidth="6" strokeLinecap="round" strokeLinejoin="round" /></svg>;
}

export function Crown({ className = "" }: { className?: string }) {
  return <svg className={`landing-crown ${className}`} viewBox="0 0 52 44" fill="none" aria-hidden="true"><path d="m5 13 10 9 8-19 9 18 15-13-6 29-32 3-4-27Z" stroke="currentColor" strokeWidth="3" strokeLinejoin="round" /></svg>;
}

export function ResearchSketch() {
  return <div className="research-sketch" aria-hidden="true"><div className="sketch-toolbar"><i /><i /><i /></div><div className="sketch-content"><div className="sketch-bars"><i /><i /><i /><i /></div><div className="sketch-pie" /></div><span>Find the story in your data.</span></div>;
}
