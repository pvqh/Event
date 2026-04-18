import { useState, useMemo } from "react";
import {
  useEvents,
  useRecommendEvents,
  useTrackSearch,
  useBookings,
  usePersonalEvents,
  useDebouncedValue,
  type EventFilters,
} from "@/hooks/use-events";
import { EventCard } from "@/components/EventCard";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import {
  Sheet,
  SheetContent,
  SheetHeader,
  SheetTitle,
  SheetFooter,
} from "@/components/ui/sheet";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Badge } from "@/components/ui/badge";
import { Search, Filter, Sparkles, Plus, X, Loader2, MapPin, Calendar } from "lucide-react";
import { motion } from "framer-motion";
import { Link } from "wouter";
import { useAuth } from "@/hooks/use-auth";

const CATEGORIES = [
  { value: "all",           label: "All Categories" },
  { value: "Concerts",      label: "🎵 Concerts" },
  { value: "Festivals",     label: "🎪 Festivals" },
  { value: "Exhibitions",   label: "🖼️ Exhibitions" },
  { value: "Theater",       label: "🎭 Theater" },
  { value: "Movies",        label: "🎬 Movies" },
  { value: "Education",     label: "📚 Education" },
  { value: "Kids",          label: "🧸 Kids" },
  { value: "Parties",       label: "🎉 Parties" },
  { value: "Sports",        label: "⚽ Sports" },
  { value: "Business",      label: "💼 Business" },
  { value: "Entertainment", label: "✨ Entertainment" },
  { value: "Recreation",    label: "🌿 Recreation" },
  { value: "Tours",         label: "🗺️ Tours" },
  { value: "Quests",        label: "🔍 Quests" },
  { value: "Charity",       label: "❤️ Charity" },
  { value: "Fashion",       label: "👗 Fashion" },
  { value: "Shopping",      label: "🛍️ Shopping" },
  { value: "Other",         label: "🌀 Other" },
];

interface FilterState {
  dateFrom: string;
  dateTo:   string;
  city:     string;
}

const EMPTY_FILTERS: FilterState = { dateFrom: "", dateTo: "", city: "" };

function activeFilterCount(f: FilterState): number {
  return [f.dateFrom, f.dateTo, f.city].filter(Boolean).length;
}

export default function Home() {
  const [search,   setSearch]   = useState("");
  const [category, setCategory] = useState("all");
  const [filterOpen, setFilterOpen] = useState(false);

  // draft state inside the sheet; only committed on "Apply"
  const [draft,    setDraft]    = useState<FilterState>(EMPTY_FILTERS);
  // applied (active) filters
  const [applied,  setApplied]  = useState<FilterState>(EMPTY_FILTERS);

  const { isAuthenticated } = useAuth();

  const debouncedSearch = useDebouncedValue(search, 400);
  const isSearching     = search !== debouncedSearch;

  const hasActiveFilters =
    debouncedSearch !== "" ||
    category !== "all"      ||
    applied.dateFrom !== "" ||
    applied.dateTo   !== "" ||
    applied.city     !== "";

  useTrackSearch(search);

  const { data: bookings }       = useBookings();
  const { data: personalEvents } = usePersonalEvents();

  const busySlots = useMemo(() => {
    const slots: { start: string; end: string }[] = [];
    if (Array.isArray(bookings)) {
      bookings.forEach((b: any) => {
        if (b.status === "confirmed" && b.event)
          slots.push({ start: b.event.startTime, end: b.event.endTime });
      });
    }
    if (Array.isArray(personalEvents)) {
      personalEvents.forEach((e: any) =>
        slots.push({ start: e.startTime, end: e.endTime })
      );
    }
    return slots;
  }, [bookings, personalEvents]);

  const filters: EventFilters = {
    search:   debouncedSearch || undefined,
    category: category !== "all" ? category : undefined,
    dateFrom: applied.dateFrom || undefined,
    dateTo:   applied.dateTo   || undefined,
    city:     applied.city     || undefined,
  };

  const { data: searchResults, isLoading: isLoadingSearch } = useEvents(
    filters,
    100,
    hasActiveFilters,
  );

  const { data: recommendations, isLoading: isLoadingRecs } =
    useRecommendEvents(busySlots);

  const clearAll = () => {
    setSearch("");
    setCategory("all");
    setApplied(EMPTY_FILTERS);
    setDraft(EMPTY_FILTERS);
  };

  const applyFilters = () => {
    setApplied({ ...draft });
    setFilterOpen(false);
  };

  const openFilterSheet = () => {
    setDraft({ ...applied }); // pre-populate with current applied values
    setFilterOpen(true);
  };

  const filterBadgeCount = activeFilterCount(applied);

  const showSearch = hasActiveFilters;
  const events     = showSearch ? searchResults : recommendations;
  const isLoading  = showSearch ? isLoadingSearch : isLoadingRecs;

  return (
    <div className="min-h-screen bg-background pb-20">

      {/* ── Hero ─────────────────────────────────────────────────────────── */}
      <section className="relative pt-20 pb-24 md:pt-32 md:pb-32 overflow-hidden">
        <div className="absolute inset-0 bg-gradient-to-br from-primary/5 via-background to-accent/5 -z-10" />
        <div className="absolute top-0 right-0 -z-10 w-[600px] h-[600px] bg-primary/10 rounded-full blur-3xl opacity-50" />

        <div className="container mx-auto px-4 text-center max-w-4xl">
          <motion.h1
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            className="font-display font-extrabold text-4xl md:text-6xl lg:text-7xl tracking-tight mb-6"
          >
            Find <span className="text-gradient">Events</span>{" "}
            <br className="hidden md:block" />
            Happening Near You
          </motion.h1>

          <motion.p
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.1 }}
            className="text-lg md:text-xl text-muted-foreground mb-10 max-w-2xl mx-auto"
          >
            Discover concerts, workshops, and meetups.
            {!isAuthenticated && (
              <span className="block mt-1 text-base">
                Or{" "}
                <Link
                  href="/create-event"
                  className="text-primary font-semibold underline underline-offset-2 hover:no-underline"
                >
                  host your own event
                </Link>{" "}
               
              </span>
            )}
          </motion.p>

          {/* Search bar */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.2 }}
            className="flex flex-col md:flex-row gap-3 max-w-2xl mx-auto glass-panel p-2 rounded-2xl"
          >
            <div className="relative flex-1">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-muted-foreground" />
              <Input
                data-testid="input-search"
                placeholder="Search events, artists, venues, cities…"
                className="pl-10 pr-10 h-12 border-0 bg-transparent focus-visible:ring-0 focus-visible:ring-offset-0"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
              />
              {search && (
                <button
                  onClick={() => setSearch("")}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground"
                  aria-label="Clear search"
                >
                  <X className="w-4 h-4" />
                </button>
              )}
            </div>
            <div className="w-px bg-border hidden md:block" />
            <div className="flex gap-2">
              <Select value={category} onValueChange={setCategory}>
                <SelectTrigger
                  data-testid="select-category"
                  className="w-full md:w-[190px] h-12 border-0 bg-transparent focus:ring-0"
                >
                  <SelectValue placeholder="Category" />
                </SelectTrigger>
                <SelectContent>
                  {CATEGORIES.map((cat) => (
                    <SelectItem key={cat.value} value={cat.value}>
                      {cat.label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
              <Button
                data-testid="button-search"
                size="lg"
                className="h-12 px-8 rounded-xl"
                onClick={hasActiveFilters ? clearAll : undefined}
                variant={hasActiveFilters ? "outline" : "default"}
              >
                {hasActiveFilters ? "Clear" : "Search"}
              </Button>
            </div>
          </motion.div>
        </div>
      </section>

      {/* ── Feed ─────────────────────────────────────────────────────────── */}
      <section className="container mx-auto px-4">
        <div className="flex items-center justify-between mb-8">
          <div className="flex items-center gap-3">
            {!showSearch && (
              <Sparkles className="w-6 h-6 text-accent animate-pulse" />
            )}
            <h2 className="text-2xl font-bold font-display">
              {showSearch ? "Search Results" : "Recommended for You"}
            </h2>

            {isSearching && (
              <span className="flex items-center gap-1.5 text-sm text-muted-foreground">
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
                Searching…
              </span>
            )}

            {showSearch && !isSearching && !isLoading && searchResults && (
              <span className="text-sm text-muted-foreground">
                {searchResults.length} result{searchResults.length !== 1 ? "s" : ""}
              </span>
            )}
          </div>

          <div className="flex items-center gap-3">
            {isAuthenticated && (
              <Link href="/create-event">
                <Button
                  data-testid="button-host-event"
                  size="sm"
                  className="gap-2 shadow-md shadow-primary/20"
                >
                  <Plus className="w-4 h-4" />
                  Host Event
                </Button>
              </Link>
            )}

            {/* Filter button — shows badge when filters are active */}
            <Button
              variant={filterBadgeCount > 0 ? "default" : "ghost"}
              className="text-muted-foreground gap-2 relative"
              data-testid="button-filters"
              onClick={openFilterSheet}
            >
              <Filter className="w-4 h-4" />
              Filters
              {filterBadgeCount > 0 && (
                <Badge className="ml-1 h-5 w-5 p-0 flex items-center justify-center text-xs rounded-full">
                  {filterBadgeCount}
                </Badge>
              )}
            </Button>
          </div>
        </div>

        {/* Active filter chips */}
        {(applied.dateFrom || applied.dateTo || applied.city) && (
          <div className="flex flex-wrap gap-2 mb-6">
            {applied.city && (
              <Badge variant="secondary" className="gap-1 pr-1">
                <MapPin className="w-3 h-3" />
                {applied.city}
                <button
                  onClick={() => setApplied(a => ({ ...a, city: "" }))}
                  className="ml-1 hover:text-destructive"
                >
                  <X className="w-3 h-3" />
                </button>
              </Badge>
            )}
            {(applied.dateFrom || applied.dateTo) && (
              <Badge variant="secondary" className="gap-1 pr-1">
                <Calendar className="w-3 h-3" />
                {applied.dateFrom || "…"} → {applied.dateTo || "…"}
                <button
                  onClick={() => setApplied(a => ({ ...a, dateFrom: "", dateTo: "" }))}
                  className="ml-1 hover:text-destructive"
                >
                  <X className="w-3 h-3" />
                </button>
              </Badge>
            )}
          </div>
        )}

        {isLoading ? (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-6">
            {[...Array(8)].map((_, i) => (
              <div key={i} className="bg-muted rounded-2xl h-[340px] animate-pulse" />
            ))}
          </div>
        ) : !events || events.length === 0 ? (
          <div className="text-center py-20 bg-muted/20 rounded-2xl border border-dashed">
            {showSearch ? (
              <>
                <p className="text-muted-foreground text-lg mb-4">
                  No events found matching your criteria.
                </p>
                <Button variant="ghost" onClick={clearAll}>
                  Clear all filters
                </Button>
              </>
            ) : (
              <p className="text-muted-foreground text-lg">
                No recommendations yet — explore and book events to personalise your feed.
              </p>
            )}
          </div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-6">
            {events.map((event: any) => (
              <EventCard
                key={event.id}
                event={event}
                isRecommendation={!showSearch && !!event.matchScore}
              />
            ))}
          </div>
        )}
      </section>

      {/* ── Filter Sheet ─────────────────────────────────────────────────── */}
      <Sheet open={filterOpen} onOpenChange={setFilterOpen}>
        <SheetContent side="right" className="w-full sm:w-[420px] flex flex-col">
          <SheetHeader className="mb-6">
            <SheetTitle className="text-xl font-bold">Filter Events</SheetTitle>
          </SheetHeader>

          <div className="flex-1 overflow-y-auto space-y-8 pr-1">

            {/* Date range */}
            <div className="space-y-4">
              <h3 className="font-semibold text-sm uppercase tracking-wide text-muted-foreground">
                Date Range
              </h3>
              <div className="grid grid-cols-2 gap-3">
                <div className="space-y-1.5">
                  <Label htmlFor="date-from" className="text-sm">From</Label>
                  <Input
                    id="date-from"
                    data-testid="input-date-from"
                    type="date"
                    value={draft.dateFrom}
                    onChange={(e) => setDraft(d => ({ ...d, dateFrom: e.target.value }))}
                    className="h-10"
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="date-to" className="text-sm">To</Label>
                  <Input
                    id="date-to"
                    data-testid="input-date-to"
                    type="date"
                    value={draft.dateTo}
                    min={draft.dateFrom || undefined}
                    onChange={(e) => setDraft(d => ({ ...d, dateTo: e.target.value }))}
                    className="h-10"
                  />
                </div>
              </div>

              {/* Quick-pick presets */}
              <div className="flex flex-wrap gap-2">
                {[
                  { label: "This week",    days: 7  },
                  { label: "This month",   days: 30 },
                  { label: "Next 3 months", days: 90 },
                ].map(({ label, days }) => (
                  <button
                    key={label}
                    onClick={() => {
                      const from = new Date();
                      const to   = new Date();
                      to.setDate(to.getDate() + days);
                      const fmt = (d: Date) => d.toISOString().slice(0, 10);
                      setDraft(d => ({ ...d, dateFrom: fmt(from), dateTo: fmt(to) }));
                    }}
                    className="px-3 py-1 text-xs rounded-full border border-border bg-muted hover:bg-muted/80 transition-colors"
                  >
                    {label}
                  </button>
                ))}
                {(draft.dateFrom || draft.dateTo) && (
                  <button
                    onClick={() => setDraft(d => ({ ...d, dateFrom: "", dateTo: "" }))}
                    className="px-3 py-1 text-xs rounded-full border border-destructive/40 text-destructive hover:bg-destructive/5 transition-colors"
                  >
                    Clear dates
                  </button>
                )}
              </div>
            </div>

            {/* City / Location */}
            <div className="space-y-3">
              <h3 className="font-semibold text-sm uppercase tracking-wide text-muted-foreground">
                City / Location
              </h3>
              <div className="relative">
                <MapPin className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground" />
                <Input
                  data-testid="input-filter-city"
                  placeholder="e.g. Moscow, Saint Petersburg…"
                  value={draft.city}
                  onChange={(e) => setDraft(d => ({ ...d, city: e.target.value }))}
                  className="pl-9 h-10"
                />
                {draft.city && (
                  <button
                    onClick={() => setDraft(d => ({ ...d, city: "" }))}
                    className="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground"
                  >
                    <X className="w-4 h-4" />
                  </button>
                )}
              </div>

              {/* City presets */}
              <div className="flex flex-wrap gap-2">
                {["Moscow", "Saint Petersburg", "Yekaterinburg", "Kazan", "Nizhny Novgorod"].map((c) => (
                  <button
                    key={c}
                    onClick={() => setDraft(d => ({ ...d, city: c }))}
                    className={`px-3 py-1 text-xs rounded-full border transition-colors ${
                      draft.city === c
                        ? "bg-primary text-primary-foreground border-primary"
                        : "border-border bg-muted hover:bg-muted/80"
                    }`}
                  >
                    {c}
                  </button>
                ))}
              </div>
            </div>
          </div>

          <SheetFooter className="pt-6 flex gap-3 border-t mt-4">
            <Button
              variant="outline"
              className="flex-1"
              onClick={() => {
                setDraft(EMPTY_FILTERS);
                setApplied(EMPTY_FILTERS);
                setFilterOpen(false);
              }}
            >
              Clear All
            </Button>
            <Button
              className="flex-1"
              data-testid="button-apply-filters"
              onClick={applyFilters}
            >
              Apply Filters
            </Button>
          </SheetFooter>
        </SheetContent>
      </Sheet>
    </div>
  );
}
