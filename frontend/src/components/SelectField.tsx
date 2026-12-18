import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from './ui/select'

interface SelectFieldProps {
  label: string
  value: string
  onChange: (value: string) => void
  options: readonly { value: string; label: string }[]
}

export function SelectField({ label, value, onChange, options }: SelectFieldProps) {
  // Radix reserves the empty string. Prefix every value so any agent ID remains valid.
  return (
    <label className="flex min-w-0 flex-col gap-1 text-xs text-muted">
      <span>{label}</span>
      <Select value={`:${value}`} onValueChange={next => onChange(next.slice(1))}>
        <SelectTrigger aria-label={label} className="w-full border-border bg-surface text-foreground">
          <SelectValue />
        </SelectTrigger>
        <SelectContent>
          {!options.some(option => option.value === '') && <SelectItem value=":">Any</SelectItem>}
          {options.map(option => (
            <SelectItem key={option.value} value={`:${option.value}`}>{option.label}</SelectItem>
          ))}
        </SelectContent>
      </Select>
    </label>
  )
}
