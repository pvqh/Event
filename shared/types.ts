// Plain TypeScript interfaces that match the Python FastAPI response shapes.
// No Drizzle dependency — safe to import from anywhere in the frontend.

export interface User {
  id: string;
  email: string | null;
  firstName: string | null;
  lastName: string | null;
  profileImageUrl: string | null;
  createdAt: string | null;
  updatedAt: string | null;
}

export interface Event {
  id: number;
  title: string;
  description: string;
  startTime: string;
  endTime: string;
  location: string;
  category: string;
  imageUrl: string | null;
  price: number;
  capacity: number | null;
  createdBy: string | null;
  createdAt: string | null;
}

export interface RecommendedEvent extends Event {
  matchScore?: number;
  matchReason?: string;
}

export interface Booking {
  id: number;
  userId: string;
  eventId: number;
  status: string;
  createdAt: string | null;
  event?: Event;
}

export interface PersonalEvent {
  id: number;
  userId: string;
  title: string;
  description: string | null;
  startTime: string;
  endTime: string;
  createdAt: string | null;
}
