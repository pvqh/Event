// Pure Zod validation schemas — no Drizzle dependency.
// Used by frontend forms to validate input before sending to FastAPI.
import { z } from "zod";

export const insertEventSchema = z.object({
  title: z.string().min(1, "Title is required"),
  description: z.string().min(1, "Description is required"),
  startTime: z.coerce.date(),
  endTime: z.coerce.date(),
  location: z.string().min(1, "Location is required"),
  category: z.string().min(1, "Category is required"),
  imageUrl: z.string().nullable().optional(),
  price: z.number().int().min(0).optional().default(0),
  capacity: z.number().int().positive().nullable().optional(),
  createdBy: z.string().nullable().optional(),
});

export const insertBookingSchema = z.object({
  eventId: z.number().int().positive(),
  status: z.string().optional().default("confirmed"),
});

export const insertPersonalEventSchema = z.object({
  title: z.string().min(1, "Title is required"),
  description: z.string().nullable().optional(),
  startTime: z.coerce.date(),
  endTime: z.coerce.date(),
});

export type InsertEvent = z.infer<typeof insertEventSchema>;
export type InsertBooking = z.infer<typeof insertBookingSchema>;
export type InsertPersonalEvent = z.infer<typeof insertPersonalEventSchema>;

export type { User, Event, RecommendedEvent, Booking, PersonalEvent } from "./types";
