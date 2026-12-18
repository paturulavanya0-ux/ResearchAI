import Link from "next/link";
import {
  ArrowRight,
  BarChart3,
  BookOpen,
  Bot,
  CheckCircle2,
  Cpu,
  Database,
  FileText,
  FlaskConical,
  Lightbulb,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { Logo } from "@/components/Logo";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

const SEVEN_AGENTS = [
  {
    num: "01",
    name: "Research Lead Agent",
    icon: Bot,
    role: "Orchestration & Planning",
    desc: "Decomposes your research question into actionable objectives, assigns specialist tasks, and coordinates execution.",
  },
  {
    num: "02",
    name: "Literature Review Agent",
    icon: BookOpen,
    role: "Crossref & OpenAlex",
    desc: "Queries live bibliographic APIs for verified papers, abstracts, DOIs, and research gaps without inventing citations.",
  },
  {
    num: "03",
    name: "Data Analysis Agent",
    icon: BarChart3,
    role: "Pandas & NumPy Profiling",
    desc: "Inspects uploaded CSV & Excel datasets for missing values, duplicates, descriptive stats, and correlation structure.",
  },
  {
    num: "04",
    name: "Hypothesis Generation Agent",
    icon: Lightbulb,
    role: "H0 / H1 Formulation",
    desc: "Synthesizes literature evidence and empirical patterns into testable research, null, and alternative hypotheses.",
  },
  {
    num: "05",
    name: "Experiment Agent",
    icon: FlaskConical,
    role: "SciPy & Statsmodels",
    desc: "Designs experimental methodologies and executes real t-tests, ANOVA, correlations, and OLS regressions on your data.",
  },
  {
    num: "06",
    name: "Critic & Validation Agent",
    icon: ShieldCheck,
    role: "Rigorous Audit Loop",
    desc: "Checks citation provenance, statistical assumptions, and biases—returning work for revision if issues arise.",
  },
  {
    num: "07",
    name: "Report Generation Agent",
    icon: FileText,
    role: "15-Section Publication",
    desc: "Compiles verified findings, tables, figures, and references into structured reports exportable as PDF and DOCX.",
  },
];

const TECH_STACK = [
  { group: "Frontend", items: ["Next.js", "React", "TypeScript", "Tailwind CSS", "shadcn/ui", "React Flow", "Recharts"] },
  { group: "Multi-Agent Backend", items: ["Python 3.12", "FastAPI", "LangGraph", "Pydantic v2", "SQLAlchemy"] },
  { group: "Scientific Analytics", items: ["Pandas", "NumPy", "SciPy", "Statsmodels", "Crossref API", "OpenAlex API"] },
  { group: "AI & Storage", items: ["Groq", "OpenAI", "Anthropic", "SQLite (Dev)", "PostgreSQL (Prod)", "PDF / DOCX Export"] },
];

export default function LandingPage() {
  return (
    <div className="min-h-screen bg-[#060e1f] text-slate-100">
      <Navbar />

      {/* Hero Section */}
      <section className="relative overflow-hidden border-b border-slate-800/80">
        <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_at_top,_rgba(6,182,212,0.16),_transparent_60%)]" />
        <div className="mx-auto max-w-7xl px-4 py-20 sm:px-6 lg:px-8 lg:py-28">
          <div className="mx-auto max-w-3xl text-center">
            <Badge className="mb-5 px-3.5 py-1 text-xs">
              <Sparkles className="h-3.5 w-3.5 text-cyan-400" />
              Powered by Coordinated 7-Agent LangGraph Workflows
            </Badge>
            <h1 className="text-4xl font-extrabold tracking-tight text-white sm:text-6xl">
              ResearchMate <span className="bg-gradient-to-r from-blue-400 to-cyan-300 bg-clip-text text-transparent">AI</span>
            </h1>
            <p className="mt-3 text-lg font-medium text-cyan-300 sm:text-xl">
              &ldquo;Your Intelligent Scientific Research Assistant.&rdquo;
            </p>
            <p className="mt-5 text-base leading-relaxed text-slate-300 sm:text-lg">
              Automate end-to-end scientific discovery with seven specialized AI agents that search real academic
              literature, profile CSV &amp; Excel datasets, formulate testable hypotheses, run SciPy &amp; Statsmodels
              tests, audit claims, and export publication-grade PDF &amp; DOCX reports.
            </p>

            <div className="mt-9 flex flex-wrap items-center justify-center gap-4">
              <Link href="/auth?mode=register">
                <Button size="lg" className="px-7">
                  Start Research
                  <ArrowRight className="h-4 w-4" />
                </Button>
              </Link>
              <a href="#agents">
                <Button variant="outline" size="lg" className="px-7">
                  Explore Features
                </Button>
              </a>
            </div>

            <div className="mt-10 flex flex-wrap items-center justify-center gap-6 text-xs text-slate-400">
              <span className="flex items-center gap-1.5">
                <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                Zero Fabricated Citations
              </span>
              <span className="flex items-center gap-1.5">
                <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                Real SciPy &amp; Statsmodels Execution
              </span>
              <span className="flex items-center gap-1.5">
                <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                Critic Revision Feedback Loop
              </span>
            </div>
          </div>
        </div>
      </section>

      {/* Seven Specialized Agents */}
      <section id="agents" className="mx-auto max-w-7xl px-4 py-20 sm:px-6 lg:px-8">
        <div className="mb-12 text-center">
          <h2 className="text-3xl font-bold text-white sm:text-4xl">Seven Specialized AI Agents</h2>
          <p className="mt-3 text-slate-400">
            Not seven isolated chatbots—a coordinated LangGraph pipeline sharing structured scientific state.
          </p>
        </div>

        <div className="grid grid-cols-1 gap-5 md:grid-cols-2 lg:grid-cols-3">
          {SEVEN_AGENTS.map((agent) => {
            const Icon = agent.icon;
            return (
              <Card key={agent.num} className="hover:border-cyan-500/40">
                <CardHeader>
                  <div className="mb-2 flex items-center justify-between">
                    <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-blue-500/15 text-cyan-400 border border-cyan-500/30">
                      <Icon className="h-5 w-5" />
                    </div>
                    <span className="font-mono text-xs font-semibold text-slate-500">AGENT {agent.num}</span>
                  </div>
                  <CardTitle>{agent.name}</CardTitle>
                  <CardDescription className="text-cyan-300/90 font-medium">{agent.role}</CardDescription>
                </CardHeader>
                <CardContent>
                  <p className="text-sm leading-relaxed text-slate-300">{agent.desc}</p>
                </CardContent>
              </Card>
            );
          })}
        </div>
      </section>

      {/* Workflow Explanation */}
      <section id="workflow" className="border-y border-slate-800/80 bg-[#081328]">
        <div className="mx-auto max-w-7xl px-4 py-20 sm:px-6 lg:px-8">
          <div className="mb-12 text-center">
            <h2 className="text-3xl font-bold text-white sm:text-4xl">Coordinated Multi-Agent Workflow</h2>
            <p className="mt-3 text-slate-400">
              Every stage updates live shared state, persists artifacts to the database, and undergoes critic validation.
            </p>
          </div>

          <div className="flex flex-wrap items-center justify-center gap-3">
            {[
              "Research Question",
              "1. Research Lead",
              "2. Literature Review",
              "3. Data Analysis",
              "4. Hypothesis Gen",
              "5. Experiment & Stats",
              "6. Critic & Validation",
              "7. Research Report",
            ].map((step, i, arr) => (
              <div key={step} className="flex items-center gap-3">
                <div className="rounded-xl border border-slate-700 bg-[#0d1d3a] px-4 py-2.5 text-sm font-medium text-white shadow-sm">
                  {step}
                </div>
                {i < arr.length - 1 && <ArrowRight className="h-4 w-4 text-cyan-400" />}
              </div>
            ))}
          </div>
          <p className="mt-6 text-center text-xs text-amber-300/90">
            Conditional Revision Edge: Agent 6 (Critic &amp; Validation) can route work back to Agent 4 (Hypothesis Generation) when evidence or alignment gaps require correction.
          </p>
        </div>
      </section>

      {/* Technology Stack */}
      <section id="stack" className="mx-auto max-w-7xl px-4 py-20 sm:px-6 lg:px-8">
        <div className="mb-12 text-center">
          <h2 className="text-3xl font-bold text-white sm:text-4xl">Built for Scientific Reliability</h2>
          <p className="mt-3 text-slate-400">
            Production-grade architecture with server-side secret encryption and reproducible statistical engines.
          </p>
        </div>

        <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {TECH_STACK.map((bucket) => (
            <Card key={bucket.group}>
              <CardHeader>
                <div className="flex items-center gap-2 text-cyan-400">
                  {bucket.group === "AI & Storage" ? <Database className="h-4 w-4" /> : <Cpu className="h-4 w-4" />}
                  <CardTitle className="text-base">{bucket.group}</CardTitle>
                </div>
              </CardHeader>
              <CardContent className="flex flex-wrap gap-2">
                {bucket.items.map((item) => (
                  <Badge key={item} variant="neutral">
                    {item}
                  </Badge>
                ))}
              </CardContent>
            </Card>
          ))}
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-slate-800/80 bg-[#040914] py-10">
        <div className="mx-auto flex max-w-7xl flex-col items-center justify-between gap-4 px-4 sm:flex-row sm:px-6 lg:px-8">
          <Logo />
          <p className="text-xs text-slate-500">
            ResearchMate AI &mdash; Automated Multi-Agent Scientific Research Platform. Built with FastAPI, LangGraph &amp; Next.js.
          </p>
        </div>
      </footer>
    </div>
  );
}
