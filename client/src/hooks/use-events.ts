import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useCallback, useState } from "react";
import { api, buildUrl, type InsertPersonalEvent } from "@shared/routes";
import { getAuthToken } from "@/lib/queryClient";

// ── Debounce utility ─────────────────────────────────────────────────────────
// Returns a copy of `value` that only updates after `delay` ms of no changes.
export function useDebouncedValue<T>(value: T, delay: number): T {
  const [debounced, setDebounced] = useState<T>(value);
  useEffect(() => {
    const timer = setTimeout(() => setDebounced(value), delay);
    return () => clearTimeout(timer);
  }, [value, delay]);
  return debounced;
}

// Shared auth-aware fetch helper.
// Adds Authorization: Bearer <token> when a JWT is present in localStorage.
function authFetch(url: string, init: RequestInit = {}): Promise<Response> {
  const token = getAuthToken();
  const headers = new Headers(init.headers);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  return fetch(url, { ...init, headers });
}

// === EVENTS ===

export interface EventFilters {
  search?:   string;
  category?: string;
  dateFrom?: string;   // ISO date  e.g. "2026-05-01"
  dateTo?:   string;   // ISO date  e.g. "2026-12-31"
  city?:     string;   // partial location match
}

export function useEvents(
  filters: EventFilters = {},
  limit = 50,
  enabled = true,
) {
  const { search, category, dateFrom, dateTo, city } = filters;
  return useQuery({
    queryKey: [api.events.list.path, search, category, dateFrom, dateTo, city, limit],
    queryFn: async () => {
      const url = new URL(window.location.origin + api.events.list.path);
      if (search)                      url.searchParams.append("search",    search);
      if (category && category !== "all") url.searchParams.append("category", category);
      if (dateFrom)                    url.searchParams.append("date_from", dateFrom);
      if (dateTo)                      url.searchParams.append("date_to",   dateTo);
      if (city)                        url.searchParams.append("city",      city);
      url.searchParams.append("limit", String(limit));

      const res = await authFetch(url.toString());
      if (!res.ok) throw new Error("Failed to fetch events");
      return res.json();
    },
    enabled,
  });
}

export function useMyEvents() {
  return useQuery({
    queryKey: [api.events.list.path, "mine"],
    queryFn: async () => {
      const url = new URL(window.location.origin + api.events.list.path);
      url.searchParams.append("mine", "true");
      const res = await authFetch(url.toString());
      if (res.status === 401) return [];
      if (!res.ok) throw new Error("Failed to fetch your events");
      return res.json();
    },
  });
}

export function useEvent(id: number) {
  return useQuery({
    queryKey: [api.events.get.path, id],
    queryFn: async () => {
      const url = buildUrl(api.events.get.path, { id });
      const res = await authFetch(url);
      if (res.status === 404) return null;
      if (!res.ok) throw new Error("Failed to fetch event");
      return res.json();
    },
    enabled: !!id && !isNaN(id),
  });
}

// ---------------------------------------------------------------------------
// Geolocation — resolves the user's city name AND coordinates.
// Coordinates are cached in sessionStorage for the tab's lifetime so we
// only call the browser geolocation API once per session.
// ---------------------------------------------------------------------------

interface UserLocation {
  city: string | null;
  lat: number | null;
  lon: number | null;
}

async function resolveUserLocation(): Promise<UserLocation> {
  const cachedCity = sessionStorage.getItem("userCity");
  const cachedLat  = sessionStorage.getItem("userLat");
  const cachedLon  = sessionStorage.getItem("userLon");

  if (cachedLat && cachedLon) {
    return {
      city: cachedCity,
      lat: parseFloat(cachedLat),
      lon: parseFloat(cachedLon),
    };
  }

  return new Promise((resolve) => {
    if (!navigator.geolocation) {
      resolve({ city: null, lat: null, lon: null });
      return;
    }

    navigator.geolocation.getCurrentPosition(
      async ({ coords }) => {
        const { latitude: lat, longitude: lon } = coords;

        // Persist raw coordinates immediately — useful even without city.
        sessionStorage.setItem("userLat", String(lat));
        sessionStorage.setItem("userLon", String(lon));

        // Best-effort reverse geocode to get a human-readable city name.
        let city: string | null = null;
        try {
          const res = await fetch(
            `https://nominatim.openstreetmap.org/reverse?lat=${lat}&lon=${lon}&format=json`,
            { headers: { "Accept-Language": "en" } },
          );
          const data = await res.json();
          city =
            data.address?.city  ||
            data.address?.town  ||
            data.address?.village ||
            data.address?.county ||
            null;
          if (city) sessionStorage.setItem("userCity", city);
        } catch {
          // city stays null — coordinates are still sent
        }

        resolve({ city, lat, lon });
      },
      () => resolve({ city: null, lat: null, lon: null }),
      { timeout: 5000 },
    );
  });
}

// ---------------------------------------------------------------------------
// Recommendations (with location + busy-slot context)
// ---------------------------------------------------------------------------

export function useRecommendEvents(busySlots?: { start: string; end: string }[]) {
  return useQuery({
    queryKey: [api.events.recommend.path],
    queryFn: async () => {
      const location = await resolveUserLocation().catch(() => ({
        city: null, lat: null, lon: null,
      }));

      const body: Record<string, unknown> = {};
      if (location.city) body.userCity = location.city;
      if (location.lat != null) body.userLat = location.lat;
      if (location.lon != null) body.userLon = location.lon;
      if (busySlots && busySlots.length > 0) body.busySlots = busySlots;

      const res = await authFetch(api.events.recommend.path, {
        method: api.events.recommend.method,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      if (!res.ok) throw new Error("Failed to fetch recommendations");
      return res.json();
    },
    staleTime: 0,
    refetchOnMount: "always",
  });
}

// ---------------------------------------------------------------------------
// Interaction tracking
// ---------------------------------------------------------------------------

export function useTrackInteraction() {
  return useCallback(
    async (action: "click" | "view" | "search", eventId?: number, query?: string) => {
      try {
        await authFetch("/api/interactions", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ action, eventId, query }),
        });
      } catch {
        // fire-and-forget — never block the UI
      }
    },
    []
  );
}

export function useTrackSearch(query: string, delay = 1200) {
  const track = useTrackInteraction();
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    if (!query || query.length < 2) return;
    if (timer.current) clearTimeout(timer.current);
    timer.current = setTimeout(() => {
      track("search", undefined, query);
    }, delay);
    return () => { if (timer.current) clearTimeout(timer.current); };
  }, [query, delay, track]);
}

export function useCreateEvent() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (data: any) => {
      const res = await authFetch(api.events.create.path, {
        method: api.events.create.method,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(data),
      });
      if (!res.ok) {
        const errorData = await res.json().catch(() => ({}));
        throw new Error(errorData.message || errorData.detail || "Failed to create event");
      }
      return res.json();
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: [api.events.list.path] });
      queryClient.invalidateQueries({ queryKey: [api.events.recommend.path] });
    },
  });
}

export function useDeleteEvent() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (id: number) => {
      const url = buildUrl(api.events.get.path, { id });
      const res = await authFetch(url, { method: "DELETE" });
      if (!res.ok) {
        const errorData = await res.json().catch(() => ({}));
        throw new Error(errorData.message || errorData.detail || "Failed to delete event");
      }
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: [api.events.list.path] });
      queryClient.invalidateQueries({ queryKey: [api.events.recommend.path] });
    },
  });
}

// === BOOKINGS ===

export function useBookings() {
  return useQuery({
    queryKey: [api.bookings.list.path],
    queryFn: async () => {
      const res = await authFetch(api.bookings.list.path);
      if (res.status === 401) return null;
      if (!res.ok) throw new Error("Failed to fetch bookings");
      return res.json();
    },
  });
}

export function useCreateBooking() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (data: { eventId: number }) => {
      const res = await authFetch(api.bookings.create.path, {
        method: api.bookings.create.method,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(data),
      });
      if (!res.ok) {
        const errorData = await res.json().catch(() => ({}));
        throw new Error(errorData.message || errorData.detail || "Failed to book event");
      }
      return res.json();
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: [api.bookings.list.path] });
      queryClient.invalidateQueries({ queryKey: [api.events.list.path] });
      queryClient.invalidateQueries({ queryKey: [api.events.recommend.path] });
    },
  });
}

export function useCancelBooking() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (id: number) => {
      const url = buildUrl(api.bookings.cancel.path, { id });
      const res = await authFetch(url, { method: api.bookings.cancel.method });
      if (!res.ok) throw new Error("Failed to cancel booking");
      return res.json();
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: [api.bookings.list.path] });
    },
  });
}

// === PERSONAL EVENTS ===

export function usePersonalEvents() {
  return useQuery({
    queryKey: [api.personalEvents.list.path],
    queryFn: async () => {
      const res = await authFetch(api.personalEvents.list.path);
      if (res.status === 401) return null;
      if (!res.ok) throw new Error("Failed to fetch personal events");
      return res.json();
    },
  });
}

export function useCreatePersonalEvent() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (data: InsertPersonalEvent) => {
      const res = await authFetch(api.personalEvents.create.path, {
        method: api.personalEvents.create.method,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(data),
      });
      if (!res.ok) throw new Error("Failed to create personal event");
      return res.json();
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: [api.personalEvents.list.path] });
    },
  });
}

export function useDeletePersonalEvent() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (id: number) => {
      const url = buildUrl(api.personalEvents.delete.path, { id });
      const res = await authFetch(url, { method: api.personalEvents.delete.method });
      if (!res.ok) throw new Error("Failed to delete event");
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: [api.personalEvents.list.path] });
    },
  });
}
