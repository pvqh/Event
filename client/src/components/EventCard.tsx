import { Link } from "wouter";
import { format } from "date-fns";
import { MapPin, Calendar, Tag, Sparkles } from "lucide-react";
import type { Event, RecommendedEvent } from "@shared/schema";
import { Badge } from "@/components/ui/badge";
import { motion } from "framer-motion";
import { useTrackInteraction } from "@/hooks/use-events";
import { useAuth } from "@/hooks/use-auth";

interface EventCardProps {
  event: Event | RecommendedEvent;
  isRecommendation?: boolean;
}

export function EventCard({ event, isRecommendation }: EventCardProps) {
  const matchReason = (event as RecommendedEvent).matchReason;
  const track = useTrackInteraction();
  const { isAuthenticated } = useAuth();

  const handleClick = () => {
    if (isAuthenticated) {
      track("click", event.id);
    }
  };

  return (
    <Link href={`/events/${event.id}`} onClick={handleClick}>
      <motion.div
        whileHover={{ y: -5 }}
        className="group relative bg-card rounded-2xl border border-border overflow-hidden cursor-pointer shadow-sm hover:shadow-xl hover:shadow-primary/10 transition-all duration-300"
      >
        <div className="aspect-[4/3] w-full overflow-hidden bg-muted relative">
          {event.imageUrl ? (
            <img
              src={event.imageUrl}
              alt={event.title}
              className="w-full h-full object-cover transition-transform duration-500 group-hover:scale-110"
            />
          ) : (
            <div className="w-full h-full bg-gradient-to-br from-primary/20 to-accent/20 flex items-center justify-center">
              <Calendar className="w-12 h-12 text-primary/40" />
            </div>
          )}

          <div className="absolute top-3 right-3 flex flex-col gap-2 items-end">
            <Badge variant="secondary" className="backdrop-blur-md bg-white/90 dark:bg-black/90 font-semibold shadow-sm">
              {event.category}
            </Badge>
            {/*{isRecommendation && (
              <Badge className="bg-accent text-accent-foreground border-accent backdrop-blur-md shadow-sm animate-pulse">
                <Sparkles className="w-3 h-3 mr-1" /> Recommended
              </Badge>
            )}*/}
          </div>

          <div className="absolute bottom-0 left-0 right-0 p-4 bg-gradient-to-t from-black/80 via-black/40 to-transparent pt-12">
            <div className="text-white font-bold text-lg leading-tight truncate">
              {event.price === 0 ? "Free" : `${event.price}₽`}
            </div>
          </div>
        </div>

        <div className="p-5">
          <div className="flex items-start justify-between gap-4 mb-2">
            <h3 className="font-display font-bold text-lg leading-tight group-hover:text-primary transition-colors line-clamp-2">
              {event.title}
            </h3>
          </div>

          <div className="space-y-2 mt-3">
            <div className="flex items-center text-sm text-muted-foreground">
              <Calendar className="w-4 h-4 mr-2 text-primary" />
              {format(new Date(event.startTime), "EEE, MMM d • h:mm a")}
            </div>
            <div className="flex items-center text-sm text-muted-foreground">
              <MapPin className="w-4 h-4 mr-2 text-primary" />
              <span className="truncate">{event.location}</span>
            </div>
          </div>

          {matchReason && (
            <div className="mt-4 p-2.5 rounded-lg bg-accent/10 border border-accent/20">
              <p className="text-xs text-accent-foreground/80 font-medium flex items-start gap-1.5">
                <Sparkles className="w-3 h-3 mt-0.5 shrink-0" />
                {matchReason}
              </p>
            </div>
          )}
        </div>
      </motion.div>
    </Link>
  );
}
