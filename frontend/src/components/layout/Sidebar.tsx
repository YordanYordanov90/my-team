import {
  Activity,
  LayoutDashboard,
  ListTodo,
  PanelLeftClose,
  PanelLeftOpen,
  Users,
  BarChart3,
} from 'lucide-react'
import { NavLink } from 'react-router-dom'

import type { ReactNode } from 'react'

interface SidebarProps {
  collapsed: boolean
  onToggleCollapsed: () => void
}

export function Sidebar({ collapsed, onToggleCollapsed }: SidebarProps) {
  return (
    <aside
      className={`flex shrink-0 flex-col border-r border-border bg-panel transition-[width] duration-200 ${
        collapsed ? 'w-14' : 'w-52'
      }`}
      aria-label="Primary"
    >
      <div className="flex h-12 items-center gap-2 border-b border-border px-3">
        <span
          className={`font-semibold tracking-tight text-accent ${collapsed ? 'sr-only' : ''}`}
        >
          My Team
        </span>
        {collapsed ? (
          <span className="text-xs font-bold text-accent" aria-hidden>
            MT
          </span>
        ) : null}
      </div>
      <nav className="flex flex-1 flex-col gap-1 p-2">
        <NavItem
          collapsed={collapsed}
          to="/"
          end
          icon={<LayoutDashboard className="size-4" aria-hidden />}
          label="Overview"
        />
        <NavItem
          collapsed={collapsed}
          to="/tasks"
          icon={<ListTodo className="size-4" aria-hidden />}
          label="Tasks"
        />
        <NavItem
          collapsed={collapsed}
          to="/activity"
          icon={<Activity className="size-4" aria-hidden />}
          label="Activity"
        />
        <NavItem
          collapsed={collapsed}
          to="/agents"
          icon={<Users className="size-4" aria-hidden />}
          label="Agents"
        />
        <NavItem
          collapsed={collapsed}
          to="/usage"
          icon={<BarChart3 className="size-4" aria-hidden />}
          label="Usage"
        />
      </nav>
      <div className="border-t border-border p-2">
        <button
          type="button"
          className="flex w-full items-center justify-center gap-2 rounded-md px-2 py-2 text-sm text-muted hover:bg-panel-muted hover:text-foreground"
          onClick={onToggleCollapsed}
          aria-expanded={!collapsed}
          aria-label={collapsed ? 'Expand navigation' : 'Collapse navigation'}
        >
          {collapsed ? <PanelLeftOpen className="size-4" /> : <PanelLeftClose className="size-4" />}
          {!collapsed ? <span>Collapse</span> : null}
        </button>
      </div>
    </aside>
  )
}

function NavItem({
  collapsed,
  to,
  end,
  icon,
  label,
}: {
  collapsed: boolean
  to: string
  end?: boolean
  icon: ReactNode
  label: string
}) {
  return (
    <NavLink
      to={to}
      end={end}
      className={({ isActive }) =>
        `flex items-center gap-2 rounded-md px-2 py-2 text-sm ${
          isActive ? 'bg-accent text-accent-foreground' : 'text-muted hover:text-foreground'
        }`
      }
    >
      {icon}
      <span className={collapsed ? 'sr-only' : ''}>{label}</span>
    </NavLink>
  )
}