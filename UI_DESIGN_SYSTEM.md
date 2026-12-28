# UI Design System — UniOptima AI

## Brand Identity
- **Product Name**: UniOptima AI
- **Tagline**: *Intelligent Scheduling. Smarter Campuses.*
- **Typography**: Inter (`400`, `500`, `600`, `700`, `800`)

## Color Palette
| Token | Hex | Usage |
|-------|-----|-------|
| Primary | `#2563EB` | Primary actions, active nav, focus rings |
| Secondary | `#6366F1` | Secondary accents, optimization jobs |
| Accent | `#14B8A6` | Laboratory badges, room utilization charts |
| Success | `#16A34A` | Published status, feasible schedules |
| Warning | `#F59E0B` | Pending/queued states, soft warnings |
| Error | `#DC2626` | Hard conflicts, destructive actions, errors |
| Light Surface | `#F8FAFC` | Light mode canvas |
| Dark Surface | `#0F172A` | Dark mode canvas |

## Reusable Primitives (`frontend-app/src/components/ui/index.tsx`)
- `Button` (`primary`, `secondary`, `outline`, `ghost`, `danger`; sizes `sm`, `md`, `lg`)
- `Card`, `Badge`, `Input`, `Alert`, `Modal`, `Skeleton`, `EmptyState`
- Accessible focus rings (`focus-visible:ring-2`), `role="alert"`, `role="dialog"`, `aria-modal="true"`, and `@media (prefers-reduced-motion: reduce)`.
