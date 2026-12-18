import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '../ui/tooltip'
import {
  Activity, ChartNoAxesColumn, Layers, LayoutDashboard, ListTodo,
  PanelLeftClose, PanelLeftOpen, Users,
} from 'lucide-react'
import { NavLink } from 'react-router-dom'

const destinations = [
  { to: '/', label: 'Overview', icon: LayoutDashboard },
  { to: '/tasks', label: 'Tasks', icon: ListTodo },
  { to: '/activity', label: 'Activity', icon: Activity },
  { to: '/agents', label: 'Agents', icon: Users },
  { to: '/usage', label: 'Usage', icon: ChartNoAxesColumn },
]

interface SidebarProps {
  collapsed: boolean
  onToggleCollapsed: () => void
}

export function Sidebar({ collapsed, onToggleCollapsed }: SidebarProps) {
  const ToggleIcon = collapsed ? PanelLeftOpen : PanelLeftClose
  return (
    <TooltipProvider delayDuration={400}>
    <aside className="sidebar" data-collapsed={collapsed} aria-label="Primary">
      <div className="brand">
        <Layers aria-hidden />
        <span>My Team</span>
      </div>
      <nav>
        {destinations.map(({ to, label, icon: Icon }) => (
          <Tooltip key={to}>
            <TooltipTrigger asChild>
              <NavLink to={to} end={to === '/'} aria-label={label}>
                <Icon size={18} aria-hidden />
                <span>{label}</span>
              </NavLink>
            </TooltipTrigger>
            {collapsed && <TooltipContent side="right">{label}</TooltipContent>}
          </Tooltip>
        ))}
      </nav>
      <button
        type="button"
        onClick={onToggleCollapsed}
        aria-expanded={!collapsed}
        aria-label={collapsed ? 'Expand navigation' : 'Collapse navigation'}
      >
        <ToggleIcon size={18} />
        <span>Collapse</span>
      </button>
    </aside>
    </TooltipProvider>
  )
}
