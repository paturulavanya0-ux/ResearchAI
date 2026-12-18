"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { LayoutDashboard, LogOut, PlusCircle, Settings, UserCheck } from "lucide-react";
import { Logo } from "@/components/Logo";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/context/AuthContext";

export function Navbar() {
  const { user, logout } = useAuth();
  const pathname = usePathname();
  const router = useRouter();

  const handleLogout = async () => {
    await logout();
    router.push("/auth");
  };

  return (
    <header className="sticky top-0 z-40 border-b border-slate-800/80 bg-[#060e1f]/90 backdrop-blur-md">
      <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
        <Logo href={user ? "/dashboard" : "/"} />

        <nav className="hidden items-center gap-6 text-sm font-medium md:flex">
          {user ? (
            <>
              <Link
                href="/dashboard"
                className={`flex items-center gap-1.5 transition-colors ${
                  pathname === "/dashboard" ? "text-cyan-400" : "text-slate-300 hover:text-white"
                }`}
              >
                <LayoutDashboard className="h-4 w-4" />
                Dashboard
              </Link>
              <Link
                href="/research/new"
                className={`flex items-center gap-1.5 transition-colors ${
                  pathname === "/research/new" ? "text-cyan-400" : "text-slate-300 hover:text-white"
                }`}
              >
                <PlusCircle className="h-4 w-4" />
                New Research
              </Link>
              <Link
                href="/settings"
                className={`flex items-center gap-1.5 transition-colors ${
                  pathname === "/settings" ? "text-cyan-400" : "text-slate-300 hover:text-white"
                }`}
              >
                <Settings className="h-4 w-4" />
                AI Providers
              </Link>
            </>
          ) : (
            <>
              <a href="#agents" className="text-slate-300 hover:text-white">
                7 AI Agents
              </a>
              <a href="#workflow" className="text-slate-300 hover:text-white">
                Workflow
              </a>
              <a href="#stack" className="text-slate-300 hover:text-white">
                Tech Stack
              </a>
            </>
          )}
        </nav>

        <div className="flex items-center gap-3">
          {user ? (
            <>
              <div className="hidden items-center gap-2 rounded-full border border-slate-800 bg-slate-900/80 px-3 py-1.5 text-xs text-slate-300 sm:flex">
                <UserCheck className="h-3.5 w-3.5 text-cyan-400" />
                <span className="max-w-[140px] truncate">{user.full_name}</span>
              </div>
              <Button variant="outline" size="sm" onClick={handleLogout}>
                <LogOut className="h-3.5 w-3.5" />
                <span className="hidden sm:inline">Logout</span>
              </Button>
            </>
          ) : (
            <>
              <Link href="/auth">
                <Button variant="ghost" size="sm">
                  Sign In
                </Button>
              </Link>
              <Link href="/auth?mode=register">
                <Button size="sm">Start Research</Button>
              </Link>
            </>
          )}
        </div>
      </div>
    </header>
  );
}
