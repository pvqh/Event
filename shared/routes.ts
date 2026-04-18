import { z } from 'zod';
import { insertEventSchema, insertBookingSchema, insertPersonalEventSchema } from './schema';

export type { InsertEvent, InsertBooking, InsertPersonalEvent } from './schema';
export type { User, Event, RecommendedEvent, Booking, PersonalEvent } from './types';

export const errorSchemas = {
  validation: z.object({ message: z.string(), field: z.string().optional() }),
  notFound: z.object({ message: z.string() }),
  internal: z.object({ message: z.string() }),
  unauthorized: z.object({ message: z.string() }),
};

export const api = {
  events: {
    list: {
      method: 'GET' as const,
      path: '/api/events' as const,
    },
    get: {
      method: 'GET' as const,
      path: '/api/events/:id' as const,
    },
    create: {
      method: 'POST' as const,
      path: '/api/events' as const,
      input: insertEventSchema,
    },
    recommend: {
      method: 'POST' as const,
      path: '/api/events/recommend' as const,
    },
  },
  bookings: {
    list: {
      method: 'GET' as const,
      path: '/api/bookings' as const,
    },
    create: {
      method: 'POST' as const,
      path: '/api/bookings' as const,
      input: z.object({ eventId: z.number() }),
    },
    cancel: {
      method: 'PATCH' as const,
      path: '/api/bookings/:id/cancel' as const,
    },
  },
  personalEvents: {
    list: {
      method: 'GET' as const,
      path: '/api/personal-events' as const,
    },
    create: {
      method: 'POST' as const,
      path: '/api/personal-events' as const,
      input: insertPersonalEventSchema,
    },
    delete: {
      method: 'DELETE' as const,
      path: '/api/personal-events/:id' as const,
    },
  },
};

export function buildUrl(path: string, params?: Record<string, string | number>): string {
  let url = path;
  if (params) {
    Object.entries(params).forEach(([key, value]) => {
      if (url.includes(`:${key}`)) {
        url = url.replace(`:${key}`, String(value));
      }
    });
  }
  return url;
}
