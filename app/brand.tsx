import Link from "next/link";
import { Activity, ArrowRight, CalendarDays, Layers3, LayoutDashboard, ShieldCheck, UsersRound } from "lucide-react";
import type { ReactNode } from "react";
import { LandingDemo } from "./landing-demo";

export function Brand({ href = "/" }: { href?: string }) {
  return <Link className="brand" href={href}>
    <span className="brand-icon"><Layers3 size={21} strokeWidth={2.15} aria-hidden /></span>BatchPilot
  </Link>;
}

export function SchedulePreview({ compact = false }: { compact?: boolean }) {
  return <div className={`product-preview ${compact ? "compact-preview" : ""}`} role="img"
    aria-label="Illustration of a BatchPilot schedule with jobs allocated across three resources">
    <div className="preview-top"><span><CalendarDays size={16} /> Resource schedule</span><span className="preview-dot">Illustration</span></div>
    <div className="preview-ticks"><span>9:00</span><span>11:00</span><span>13:00</span><span>15:00</span></div>
    {[["Station A", "12%", "27%", "54%", "29%"], ["Station B", "3%", "20%", "34%", "40%"], ["Station C", "23%", "26%", "65%", "22%"]].map(([name, left, width, second, w2], index) => <div key={name} className="preview-row">
      <span>{name}</span><div><i style={{ left, width }} className={index === 1 ? "violet-bar" : ""} /><i style={{ left: second, width: w2 }} className={index === 1 ? "amber-bar" : ""} /></div>
    </div>)}
    <div className="preview-footer"><Activity size={16} /><span>Review changes before updating the schedule</span></div>
  </div>;
}

export function AuthFrame({ heading, description, children }: { heading: string; description: string; children: ReactNode }) {
  return <div className="auth-layout">
    <div className="auth-main">
      <header><Brand /><Link href="/" className="text-link">Back to home</Link></header>
      <main className="auth-center">
        <div className="auth-heading"><h1>{heading}</h1><p>{description}</p></div>
        {children}
      </main>
      <div className="auth-footer"><ShieldCheck size={15} /> Secure account access</div>
    </div>
    <aside className="auth-visual">
      <div className="auth-visual-inner">
        <SchedulePreview compact />
        <h2>Keep work moving when plans change.</h2>
        <p>See what your team has committed to and review a new schedule when a resource goes offline.</p>
      </div>
    </aside>
  </div>;
}

const features = [
  { icon: LayoutDashboard, title: "Plan around real capacity", description: "Check deadlines against available resources before confirming work." },
  { icon: Activity, title: "Recover after an outage", description: "Compare the revised schedule with the active plan, then approve the changes." },
  { icon: UsersRound, title: "Bring your team", description: "Invite teammates into a shared workspace with its own jobs and resources." },
];

export function PublicHome() {
  return <div className="public-site">
    <header className="public-header content-width"><Brand /><nav aria-label="Account">
      <a href="#demo" className="button neutral public-demo-link">Try the demo</a>
      <Link href="/login/" className="button neutral">Sign in</Link>
      <Link href="/signup/" className="button primary">Create account <ArrowRight size={16} /></Link>
    </nav></header>
    <main>
      <section className="hero content-width">
        <div className="hero-copy">
          <h1>Plan the work.<br /><span>Handle the unexpected.</span></h1>
          <p>BatchPilot helps your team check capacity, schedule jobs, and recover when a resource becomes unavailable.</p>
          <div className="hero-actions"><Link href="/signup/" className="button primary">Create your workspace <ArrowRight size={17} /></Link>
            <a href="#demo" className="button quiet">Try the winter camp scenario</a></div>
        </div>
        <div className="hero-visual"><LandingDemo /></div>
      </section>
      <section id="features" className="public-features content-width" aria-label="What you can do with BatchPilot">
        {features.map(({ icon: Icon, title, description }) => <article key={title}><span className="feature-icon"><Icon size={20} /></span>
          <h2>{title}</h2><p>{description}</p></article>)}
      </section>
    </main>
    <footer className="public-footer content-width">
      <div className="footer-intro"><Brand /><p>Keep your team’s work moving, even when plans change.</p></div>
      <nav className="footer-links" aria-label="Footer navigation">
        <div><strong>Explore</strong><a href="#features">Features</a><a href="#demo">Try the demo</a></div>
        <div><strong>Your account</strong><Link href="/login/">Sign in</Link><Link href="/signup/">Create account</Link><Link href="/forgot-password/">Reset password</Link></div>
      </nav>
      <div className="footer-bottom">© {new Date().getFullYear()} BatchPilot</div>
    </footer>
  </div>;
}
