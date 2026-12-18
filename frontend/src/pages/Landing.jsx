import { SiteHeader, Hero, StatsBand, ProductsSection, ProgrammeSection, AboutSection, LeadershipSection, CtaBand, SiteFooter } from "./site/parts.jsx";

/* Home page: every public section on one scrolling page. */
export default function Landing() {
  return (
    <div className="min-h-screen bg-[#F7F9FC] text-navy-900">
      <SiteHeader anchors />
      <Hero />
      <StatsBand />
      <ProductsSection />
      <ProgrammeSection />
      <AboutSection />
      <LeadershipSection />
      <CtaBand />
      <SiteFooter anchors />
    </div>
  );
}
