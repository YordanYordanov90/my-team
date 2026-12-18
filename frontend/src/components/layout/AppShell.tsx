import { useRef, useState, type PointerEvent, type ReactNode } from 'react'

import { Sidebar } from './Sidebar'

const NAVIGATION_KEY = 'my-team.dashboard.collapsed'

interface AppShellProps {
  title: string
  topBar?: ReactNode
  children: ReactNode
}

export function AppShell({ title, topBar, children }: AppShellProps) {
  const [collapsed, setCollapsed] = useState(() => sessionStorage.getItem(NAVIGATION_KEY) === 'true')
  const grid = useRef<HTMLDivElement>(null)

  function highlightDots(event: PointerEvent<HTMLDivElement>) {
    if (event.pointerType === 'mouse') {
      grid.current?.style.setProperty('--pointer', `${event.clientX}px ${event.clientY}px`)
    }
  }

  function clearHighlight() {
    grid.current?.style.removeProperty('--pointer')
  }

  function toggleNavigation() {
    sessionStorage.setItem(NAVIGATION_KEY, String(!collapsed))
    setCollapsed(!collapsed)
  }

  return (
    <div
      className="workspace flex min-h-dvh flex-col md:flex-row"
      onPointerMove={highlightDots}
      onPointerLeave={clearHighlight}
      onPointerCancel={clearHighlight}
    >
      <div ref={grid} className="dot-grid" aria-hidden="true" />
      <Sidebar
        collapsed={collapsed}
        onToggleCollapsed={toggleNavigation}
      />
      <div className="mx-auto flex w-full max-w-[1500px] min-w-0 flex-1 flex-col px-4 md:px-7">
        <header className="flex flex-wrap items-center gap-1 py-4 sm:gap-3 md:pt-8 md:pb-6">
          <h1 className="text-[1.7rem] font-semibold tracking-tight">{title}</h1>
          <div className="flex flex-wrap sm:ml-auto items-center gap-3">{topBar}</div>
        </header>
        <main className="min-w-0 flex-1 pb-8">{children}</main>
      </div>
    </div>
  )
}
