import { Briefcase, FileSearch, LogOut, ScrollText, Users, type LucideIcon } from "lucide-react";
import { Link, NavLink, useNavigate } from "react-router";

import { useLogout } from "../hooks/useAuth.ts";
import { ROLE_LABELS } from "../lib/constants.ts";
import type { User, UserRole } from "../types/user.ts";
import { WorkspaceLinkPanel } from "./WorkspaceLinkPanel.tsx";

interface NavItem {
  to: string;
  label: string;
  icon: LucideIcon;
  roles: UserRole[];
}

const NAV_ITEMS: NavItem[] = [
  { to: "/jobs", label: "İlanlar", icon: Briefcase, roles: ["member"] },
  { to: "/users", label: "Kullanıcılar", icon: Users, roles: ["admin"] },
  { to: "/audit", label: "Denetim", icon: ScrollText, roles: ["admin"] },
  { to: "/cv-checks", label: "CV Değerlendirmelerim", icon: FileSearch, roles: ["member"] },
];

interface SidebarProps {
  user: User;
}

export function Sidebar({ user }: SidebarProps) {
  const logout = useLogout();
  const navigate = useNavigate();
  const items = NAV_ITEMS.filter((item) => item.roles.includes(user.role));

  const handleLogout = () => {
    logout.mutate(undefined, {
      onSettled: () => {
        void navigate(user.role === "admin" ? "/login" : "/", { replace: true });
      },
    });
  };

  return (
    <aside className="sticky top-0 flex h-screen w-18 shrink-0 flex-col border-r border-line bg-surface xl:w-62">
      <div className="flex h-16 items-center px-4 xl:px-6">
        <Link to="/" className="text-lg font-semibold text-brand-700" title="Ana sayfa">
          <span className="xl:hidden">K</span>
          <span className="hidden xl:inline">KariyerAI</span>
        </Link>
      </div>

      <nav aria-label="Ana menü" className="flex-1 space-y-1 px-3">
        {items.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            title={label}
            className={({ isActive }) =>
              `flex h-10 items-center gap-3 rounded-md px-3 text-sm font-medium focus-visible:outline-2 focus-visible:outline-accent-500 ${isActive ? "bg-brand-50 text-brand-700" : "text-ink-muted hover:bg-fill-muted hover:text-ink"}`
            }
          >
            <Icon size={20} strokeWidth={1.75} aria-hidden="true" />
            <span className="hidden xl:inline">{label}</span>
          </NavLink>
        ))}
      </nav>

      <div className="border-t border-line p-3">
        {user.is_guest ? (
          // Misafirin hesabı yok: çıkış yaparsa çalışma alanına yalnızca bağlantıyla dönebilir.
          <WorkspaceLinkPanel />
        ) : (
          <>
            <div className="mb-2 hidden px-3 xl:block">
              <p className="truncate text-sm font-medium text-ink">{user.full_name}</p>
              <span className="mt-1 inline-block rounded-full bg-brand-50 px-2 py-0.5 text-xs font-medium text-brand-700">
                {ROLE_LABELS[user.role]}
              </span>
            </div>
            <button
              type="button"
              onClick={handleLogout}
              aria-label="Çıkış yap"
              className="flex h-10 w-full items-center gap-3 rounded-md px-3 text-sm font-medium text-ink-muted hover:bg-fill-muted hover:text-ink focus-visible:outline-2 focus-visible:outline-accent-500"
            >
              <LogOut size={20} strokeWidth={1.75} aria-hidden="true" />
              <span className="hidden xl:inline">Çıkış</span>
            </button>
          </>
        )}
      </div>
    </aside>
  );
}
