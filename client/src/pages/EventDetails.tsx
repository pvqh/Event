import { useRoute } from "wouter";
import { useEvent } from "@/hooks/use-events";
import { Button } from "@/components/ui/button";
import { Calendar, MapPin, Clock, Share2, ArrowLeft } from "lucide-react";
import { Link } from "wouter";
import { BookingDialog } from "@/components/BookingDialog";
import { useState } from "react";
import { format } from "date-fns";
import { Skeleton } from "@/components/ui/skeleton";

export default function EventDetails() {
  const [match, params] = useRoute("/events/:id");
  const id = parseInt(params?.id || "0");
  const { data: event, isLoading } = useEvent(id);
  const [isBookingOpen, setIsBookingOpen] = useState(false);

  if (isLoading) return <EventDetailsSkeleton />;
  if (!event) return <div className="p-10 text-center">Event not found</div>;

  return (
    <div className="min-h-screen bg-background">
      {/* Hero Image */}
      <div className="h-[40vh] md:h-[50vh] relative bg-muted overflow-hidden">
        {event.imageUrl ? (
          <img src={event.imageUrl} alt={event.title} className="w-full h-full object-cover" />
        ) : (
          <div className="w-full h-full bg-gradient-to-br from-primary/30 to-accent/30 flex items-center justify-center">
            <Calendar className="w-20 h-20 text-primary/50" />
          </div>
        )}
        <div className="absolute inset-0 bg-gradient-to-t from-background to-transparent" />
        
        <Link href="/" className="absolute top-6 left-6 md:top-10 md:left-10">
           <Button variant="secondary" size="icon" className="rounded-full backdrop-blur-md bg-background/50 hover:bg-background/80">
             <ArrowLeft className="w-5 h-5" />
           </Button>
        </Link>
      </div>

      <div className="container mx-auto px-4 -mt-32 relative z-10 pb-20">
        <div className="grid md:grid-cols-3 gap-8">
          {/* Main Content */}
          <div className="md:col-span-2">
            <div className="bg-card border border-border rounded-3xl p-6 md:p-8 shadow-xl">
              <span className="text-primary font-semibold tracking-wide uppercase text-sm mb-2 block">
                {event.category}
              </span>
              <h1 className="font-display font-bold text-3xl md:text-5xl mb-6 text-foreground leading-tight">
                {event.title}
              </h1>

              <div className="flex flex-col gap-4 mb-8">
                <div className="flex items-center gap-3 text-muted-foreground">
                  <div className="w-10 h-10 rounded-full bg-primary/10 flex items-center justify-center shrink-0">
                    <Calendar className="w-5 h-5 text-primary" />
                  </div>
                  <div>
                    <p className="font-semibold text-foreground">Date & Time</p>
                    <p>{format(new Date(event.startTime), "EEEE, MMMM do yyyy")}</p>
                    <p>{format(new Date(event.startTime), "h:mm a")} - {format(new Date(event.endTime), "h:mm a")}</p>
                  </div>
                </div>

                <div className="flex items-center gap-3 text-muted-foreground">
                  <div className="w-10 h-10 rounded-full bg-primary/10 flex items-center justify-center shrink-0">
                    <MapPin className="w-5 h-5 text-primary" />
                  </div>
                  <div>
                    <p className="font-semibold text-foreground">Location</p>
                    <p>{event.location}</p>
                  </div>
                </div>
              </div>

              <div className="prose prose-lg dark:prose-invert max-w-none">
                <h3 className="font-display text-xl font-bold mb-3">About this event</h3>
                <p className="whitespace-pre-wrap text-muted-foreground leading-relaxed">
                  {event.description}
                </p>
              </div>
            </div>
          </div>

          {/* Sidebar Booking Card */}
          <div className="md:col-span-1">
            <div className="sticky top-24 bg-card border border-border rounded-3xl p-6 shadow-xl space-y-6">
              <div className="text-center">
                <p className="text-sm text-muted-foreground mb-1">Ticket Price</p>
                <p className="font-display font-bold text-4xl text-foreground">
                  {event.price === 0 ? "Free" : `$${event.price}`}
                </p>
              </div>

              <Button 
                size="lg" 
                className="w-full h-14 text-lg rounded-xl shadow-lg shadow-primary/25" 
                onClick={() => setIsBookingOpen(true)}
              >
                Book Now
              </Button>

              <p className="text-xs text-center text-muted-foreground">
                Limited capacity available. Book soon!
              </p>

              <hr className="border-border" />

              <div className="flex justify-center">
                <Button variant="ghost" className="text-muted-foreground hover:text-foreground">
                  <Share2 className="w-4 h-4 mr-2" />
                  Share Event
                </Button>
              </div>
            </div>
          </div>
        </div>
      </div>

      <BookingDialog 
        event={event} 
        isOpen={isBookingOpen} 
        onClose={() => setIsBookingOpen(false)} 
      />
    </div>
  );
}

function EventDetailsSkeleton() {
  return (
    <div className="min-h-screen bg-background">
      <Skeleton className="h-[40vh] w-full" />
      <div className="container mx-auto px-4 -mt-32 relative z-10">
        <div className="grid md:grid-cols-3 gap-8">
          <div className="md:col-span-2 space-y-4">
            <Skeleton className="h-[400px] w-full rounded-3xl" />
          </div>
          <div className="md:col-span-1">
            <Skeleton className="h-[300px] w-full rounded-3xl" />
          </div>
        </div>
      </div>
    </div>
  );
}
