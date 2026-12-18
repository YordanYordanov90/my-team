import { format, isValid, parseISO, subDays } from 'date-fns'
import { CalendarDays, Check } from 'lucide-react'
import { useState } from 'react'

import type { UsageReportParams } from '../../types/usage'
import { Button } from '../ui/button'
import { Calendar } from '../ui/calendar'
import { Input } from '../ui/input'
import { Popover, PopoverContent, PopoverTrigger } from '../ui/popover'

interface UsageFiltersProps {
  params: UsageReportParams
  onChange: (patch: Partial<UsageReportParams>) => void
}

const dateFormat = 'yyyy-MM-dd'

export function UsageFilters({ params, onChange }: UsageFiltersProps) {
  function showWeek() {
    const today = new Date()
    onChange({ from: format(subDays(today, 6), dateFormat), to: format(today, dateFormat) })
  }

  return (
    <div className="flex flex-wrap items-end gap-3">
      <DateCalendar label="From" value={params.from} onChange={(from) => onChange({ from })} />
      <DateCalendar label="To" value={params.to} onChange={(to) => onChange({ to })} />
      <Button variant="outline" type="button" onClick={showWeek}>
        Last 7 days
      </Button>
    </div>
  )
}

interface DateCalendarProps {
  label: string
  value: string
  onChange: (value: string) => void
}

function DateCalendar({ label, value, onChange }: DateCalendarProps) {
  const [open, setOpen] = useState(false)
  const [draft, setDraft] = useState(value)
  const selected = parseISO(value)
  const valid = /^\d{4}-\d{2}-\d{2}$/.test(draft) && isValid(parseISO(draft))
  const name = `${label.toLowerCase()} date`

  function apply(date: string) {
    onChange(date)
    setOpen(false)
  }

  return (
    <div className="flex flex-col gap-1">
      <span className="text-xs text-muted">{label}</span>
      <Popover
        open={open}
        onOpenChange={next => {
          if (next) setDraft(value)
          setOpen(next)
        }}
      >
        <PopoverTrigger asChild>
          <Button
            type="button"
            variant="outline"
            aria-label={`Choose ${name}`}
            aria-description={value}
            className="justify-between gap-4 bg-surface font-normal hover:bg-panel-muted hover:text-foreground"
          >
            {isValid(selected) ? format(selected, 'MMM d, yyyy') : 'Pick a date'}
            <CalendarDays className="text-muted" />
          </Button>
        </PopoverTrigger>
        <PopoverContent align="start" aria-label={`Choose ${name}`} className="w-auto rounded-xl p-0">
          <Calendar
            mode="single"
            required
            autoFocus
            selected={isValid(selected) ? selected : undefined}
            defaultMonth={isValid(selected) ? selected : undefined}
            classNames={{ today: 'rounded-md ring-1 ring-inset ring-accent/60' }}
            onSelect={date => apply(format(date, dateFormat))}
          />
          <form
            className="flex gap-2 border-t p-3"
            onSubmit={event => {
              event.preventDefault()
              if (valid) apply(draft)
            }}
          >
            <Input
              aria-label={`Enter ${name} (YYYY-MM-DD)`}
              aria-invalid={!valid}
              placeholder="YYYY-MM-DD"
              value={draft}
              onChange={event => setDraft(event.target.value)}
              className="w-40 font-mono text-sm"
            />
            <Button type="submit" size="icon" aria-label={`Apply ${name}`} disabled={!valid}>
              <Check />
            </Button>
          </form>
        </PopoverContent>
      </Popover>
    </div>
  )
}
