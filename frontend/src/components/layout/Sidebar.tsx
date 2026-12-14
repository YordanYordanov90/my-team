import { LayoutDashboard, PanelLeftClose, PanelLeftOpen } from 'lucide-react'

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
          active
          collapsed={collapsed}
          icon={<LayoutDashboard className="size-4" aria-hidden />}
          label="Overview"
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
  active,
  collapsed,
  icon,
  label,
}: {
  active?: boolean
  collapsed: boolean
  icon: ReactNode
  label: string
}) {
  return (
    <span
      className={`flex items-center gap-2 rounded-md px-2 py-2 text-sm ${
        active
          ? 'bg-accent text-accent-foreground'
          : 'text-muted'
      }`}
      aria-current={active ? 'page' : undefined}
    >
      {icon}
      <span className={collapsed ? 'sr-only' : ''}>{label}</span>
    </span>
  )
}