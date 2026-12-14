import { useState, type ReactNode } from 'react'

import { Sidebar } from './Sidebar'

interface AppShellProps {
  title: string
  topBar?: ReactNode
  children: ReactNode
}

export function AppShell({ title, topBar, children }: AppShellProps) {
  const [collapsed, setCollapsed] = useState(false)

  return (
    <div className="flex min-h-dvh bg-surface">
      <Sidebar
        collapsed={collapsed}
        onToggleCollapsed={() => setCollapsed((value) => !value)}
      />
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex flex-wrap items-center gap-3 border-b border-border bg-panel px-4 py-3">
          <h1 className="text-sm font-medium text-muted">{title}</h1>
          <div className="ml-auto flex flex-wrap items-center gap-3">{topBar}</div>
        </header>
        <main className="flex-1 overflow-auto p-4 md:p-6">{children}</main>
      </div>
    </div>
  )
}