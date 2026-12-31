-- US Top 5 (31 Dec 2026): run once. Lets the Track record store the new "trend" view
-- (one list, momentum + early trend, trailing stop). Existing rows are not changed.
alter table public.gm_ideas drop constraint if exists gm_ideas_view_check;
alter table public.gm_ideas add constraint gm_ideas_view_check check (view in ('swing', 'positional', 'trend'));
-- the same for My trades ("I took this trade" on a Top 5 card)
alter table public.gm_trades drop constraint if exists gm_trades_view_check;
alter table public.gm_trades add constraint gm_trades_view_check check (view in ('swing', 'positional', 'trend'));
