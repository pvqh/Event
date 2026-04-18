import { useAuth } from "@/hooks/use-auth";
import { useBookings, useMyEvents, useDeleteEvent } from "@/hooks/use-events";
import { EventCard } from "@/components/EventCard";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Loader2, Plus, Trash2, Calendar, Star } from "lucide-react";
import { Link } from "wouter";
import { useToast } from "@/hooks/use-toast";
import { format } from "date-fns";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog";

export default function Profile() {
  const { user, isAuthenticated, isLoading } = useAuth();
  const { data: bookings, isLoading: bookingsLoading } = useBookings();
  const { data: myEvents, isLoading: myEventsLoading } = useMyEvents();
  const { mutate: deleteEvent, isPending: isDeleting } = useDeleteEvent();
  const { toast } = useToast();

  if (isLoading) {
    return (
      <div className="p-20 flex justify-center">
        <Loader2 className="animate-spin w-8 h-8 text-primary" />
      </div>
    );
  }

  if (!isAuthenticated) {
    return (
      <div className="min-h-screen flex flex-col items-center justify-center gap-4 px-4">
        <div className="w-16 h-16 rounded-2xl bg-primary/10 flex items-center justify-center">
          <Star className="w-8 h-8 text-primary" />
        </div>
        <h2 className="font-display font-bold text-2xl">Sign in to view your profile</h2>
        <Button size="lg" onClick={() => window.location.href = "/api/login"}>
          Log In
        </Button>
      </div>
    );
  }

  const upcomingBookings = bookings?.filter((b: any) => new Date(b.event.startTime) > new Date()) || [];
  const pastBookings = bookings?.filter((b: any) => new Date(b.event.startTime) <= new Date()) || [];

  const handleDeleteEvent = (id: number, title: string) => {
    deleteEvent(id, {
      onSuccess: () => {
        toast({ title: `"${title}" has been deleted.` });
      },
      onError: (err) => {
        toast({ title: "Failed to delete event", description: err.message, variant: "destructive" });
      },
    });
  };

  return (
    <div className="min-h-screen bg-background pt-10 pb-20">
      <div className="container mx-auto px-4">
        {/* Profile Header */}
        <div className="flex flex-col items-center mb-12">
          <Avatar className="w-24 h-24 mb-4 border-4 border-primary/20">
            <AvatarImage src={user?.profileImageUrl ?? undefined} />
            <AvatarFallback className="text-2xl font-bold bg-primary text-primary-foreground">
              {user?.firstName?.[0]}{user?.lastName?.[0]}
            </AvatarFallback>
          </Avatar>
          <h1 className="font-display font-bold text-3xl">{user?.firstName} {user?.lastName}</h1>
          <p className="text-muted-foreground">{user?.email}</p>

          <div className="flex gap-6 mt-4">
            <div className="text-center">
              <p className="font-bold text-xl">{bookings?.length ?? 0}</p>
              <p className="text-xs text-muted-foreground">Bookings</p>
            </div>
            <div className="w-px bg-border" />
            <div className="text-center">
              <p className="font-bold text-xl">{myEvents?.length ?? 0}</p>
              <p className="text-xs text-muted-foreground">Events Hosted</p>
            </div>
          </div>
        </div>

        <Tabs defaultValue="upcoming" className="w-full max-w-5xl mx-auto">
          <TabsList className="grid w-full grid-cols-3 mb-8">
            <TabsTrigger value="upcoming" data-testid="tab-upcoming">
              <Calendar className="w-4 h-4 mr-2" />
              Upcoming
            </TabsTrigger>
            <TabsTrigger value="hosted" data-testid="tab-my-events">
              <Star className="w-4 h-4 mr-2" />
              My Events
              {myEvents && myEvents.length > 0 && (
                <Badge variant="secondary" className="ml-2 text-xs">{myEvents.length}</Badge>
              )}
            </TabsTrigger>
            <TabsTrigger value="history" data-testid="tab-history">Past</TabsTrigger>
          </TabsList>

          {/* Upcoming Bookings */}
          <TabsContent value="upcoming">
            {bookingsLoading ? (
              <div className="p-10 flex justify-center"><Loader2 className="animate-spin" /></div>
            ) : upcomingBookings.length === 0 ? (
              <div className="text-center py-20 bg-muted/20 rounded-2xl border border-dashed">
                <Calendar className="w-10 h-10 mx-auto text-muted-foreground/50 mb-3" />
                <p className="text-muted-foreground mb-4">You haven't booked any upcoming events yet.</p>
                <Link href="/">
                  <Button variant="outline">Browse Events</Button>
                </Link>
              </div>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
                {upcomingBookings.map((booking: any) => (
                  <EventCard key={booking.id} event={booking.event} />
                ))}
              </div>
            )}
          </TabsContent>

          {/* My Hosted Events */}
          <TabsContent value="hosted">
            <div className="flex justify-between items-center mb-6">
              <h3 className="font-semibold text-lg">Events you've created</h3>
              <Link href="/create-event">
                <Button size="sm" className="gap-2" data-testid="button-create-event">
                  <Plus className="w-4 h-4" />
                  Create New Event
                </Button>
              </Link>
            </div>

            {myEventsLoading ? (
              <div className="p-10 flex justify-center"><Loader2 className="animate-spin" /></div>
            ) : !myEvents || myEvents.length === 0 ? (
              <div className="text-center py-20 bg-muted/20 rounded-2xl border border-dashed">
                <Star className="w-10 h-10 mx-auto text-muted-foreground/50 mb-3" />
                <p className="text-muted-foreground mb-2">You haven't hosted any events yet.</p>
                <p className="text-sm text-muted-foreground mb-6">
                  Create your first event and it'll be recommended to people with matching interests.
                </p>
                <Link href="/create-event">
                  <Button data-testid="button-create-first-event">
                    <Plus className="w-4 h-4 mr-2" />
                    Create Your First Event
                  </Button>
                </Link>
              </div>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
                {myEvents.map((event: any) => (
                  <div key={event.id} className="relative group" data-testid={`card-my-event-${event.id}`}>
                    <EventCard event={event} />
                    <div className="absolute top-3 right-3 opacity-0 group-hover:opacity-100 transition-opacity">
                      <AlertDialog>
                        <AlertDialogTrigger asChild>
                          <Button
                            size="icon"
                            variant="destructive"
                            className="h-8 w-8 shadow-lg"
                            data-testid={`button-delete-event-${event.id}`}
                          >
                            <Trash2 className="w-4 h-4" />
                          </Button>
                        </AlertDialogTrigger>
                        <AlertDialogContent>
                          <AlertDialogHeader>
                            <AlertDialogTitle>Delete this event?</AlertDialogTitle>
                            <AlertDialogDescription>
                              "{event.title}" will be permanently removed from the platform and will no longer
                              appear in search or recommendations.
                            </AlertDialogDescription>
                          </AlertDialogHeader>
                          <AlertDialogFooter>
                            <AlertDialogCancel>Keep it</AlertDialogCancel>
                            <AlertDialogAction
                              className="bg-destructive hover:bg-destructive/90"
                              onClick={() => handleDeleteEvent(event.id, event.title)}
                              disabled={isDeleting}
                            >
                              {isDeleting ? <Loader2 className="animate-spin w-4 h-4 mr-2" /> : null}
                              Delete Event
                            </AlertDialogAction>
                          </AlertDialogFooter>
                        </AlertDialogContent>
                      </AlertDialog>
                    </div>
                    <div className="mt-2 px-1">
                      <Badge variant="outline" className="text-xs">
                        {new Date(event.startTime) > new Date() ? "🟢 Upcoming" : "⚫ Past"}
                      </Badge>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </TabsContent>

          {/* Past Bookings */}
          <TabsContent value="history">
            {pastBookings.length === 0 ? (
              <div className="text-center py-20 text-muted-foreground">
                No past events yet.
              </div>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
                {pastBookings.map((booking: any) => (
                  <div key={booking.id} className="opacity-70 grayscale hover:grayscale-0 transition-all">
                    <EventCard event={booking.event} />
                  </div>
                ))}
              </div>
            )}
          </TabsContent>
        </Tabs>
      </div>
    </div>
  );
}
