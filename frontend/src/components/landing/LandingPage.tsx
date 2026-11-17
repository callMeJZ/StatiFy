import { useEffect, useState } from "react";
import { LandingFooter, LandingNavbar, landingLinks } from "./LandingNavbar";
import { AccessModes, FeaturesSection, HeroSection, HowItWorks, ResearchFeatures, TeamSection } from "./LandingSections";
import "./landing.css";

export function LandingPage({ section }: { section?: string }) {
  const [activeSection, setActiveSection] = useState("home");
  useEffect(() => {
    document.title = "StatiFy — Turn your data into real insights";
    const target = document.getElementById(section ?? "home");
    target?.scrollIntoView?.({ behavior: window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth", block: "start" });
  }, [section]);
  useEffect(() => {
    if (!("IntersectionObserver" in window)) return;
    const observer = new IntersectionObserver((entries) => {
      for (const entry of entries) if (entry.isIntersecting) setActiveSection(entry.target.id);
    }, { rootMargin: "-15% 0px -55% 0px" });
    landingLinks.forEach(({ id }) => { const target = document.getElementById(id); if (target) observer.observe(target); });
    return () => observer.disconnect();
  }, []);
  return <div className="landing-page"><a className="landing-skip" href="#landing-main" onClick={(event) => { event.preventDefault(); document.getElementById("landing-main")?.focus(); }}>Skip to main content</a><LandingNavbar activeSection={activeSection} /><main id="landing-main" tabIndex={-1}><HeroSection /><FeaturesSection /><HowItWorks /><ResearchFeatures /><AccessModes /><TeamSection /></main><LandingFooter /></div>;
}
