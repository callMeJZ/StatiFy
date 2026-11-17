import { useEffect, useRef, useState } from "react";
import { Icon } from "../Icons";
import { BrandLogo } from "./LandingArtwork";

export const landingLinks = [
  { id: "home", label: "Home" },
  { id: "features", label: "Features" },
  { id: "how-it-works", label: "How It Works" },
  { id: "about", label: "About" },
];

function scrollToSection(id: string) {
  document.getElementById(id)?.scrollIntoView?.({ behavior: window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth" });
}

export function LandingNavbar({ activeSection = "home" }: { activeSection?: string }) {
  const [open, setOpen] = useState(false);
  const menuButton = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    const close = (event: KeyboardEvent) => { if (event.key === "Escape" && open) { setOpen(false); menuButton.current?.focus(); } };
    window.addEventListener("keydown", close);
    return () => window.removeEventListener("keydown", close);
  }, [open]);
  return <header className="landing-header"><div className="landing-container landing-header-inner">
    <a href="#/" aria-label="StatiFy home" onClick={() => setOpen(false)}><BrandLogo /></a>
    <nav id="landing-navigation" className={`landing-navigation ${open ? "is-open" : ""}`} aria-label="Main navigation">
      {landingLinks.map(({ id, label }) => <a key={id} href={`#/?section=${id}`} aria-current={activeSection === id ? "location" : undefined} onClick={() => { setOpen(false); scrollToSection(id); }}>{label}</a>)}
    </nav>
    <div className="landing-header-actions"><a className="landing-button landing-button-primary landing-login" href="#/login"><Icon name="user" size={17} /> Login</a><button ref={menuButton} className="landing-menu-button" aria-label={open ? "Close navigation" : "Open navigation"} aria-expanded={open} aria-controls="landing-navigation" onClick={() => setOpen(!open)}><Icon name={open ? "close" : "menu"} /></button></div>
  </div></header>;
}

export function LandingFooter() {
  return <footer className="landing-footer"><div className="landing-container landing-footer-inner"><div><a href="#/" aria-label="StatiFy home"><BrandLogo /></a><p>Statistical Analysis<br />for a Brighter Tomorrow.</p></div><nav aria-label="Footer navigation">{landingLinks.map(({ id, label }) => <a key={id} href={`#/?section=${id}`} onClick={() => scrollToSection(id)}>{label}</a>)}</nav><p className="landing-copyright">© {new Date().getFullYear()} StatiFy.<br />All rights reserved.</p></div></footer>;
}
