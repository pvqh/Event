import { useState } from "react";
import { useBookings, usePersonalEvents, useCreatePersonalEvent, useDeletePersonalEvent } from "@/hooks/use-events";
import { useAuth } from "@/hooks/use-auth";
import { DayPicker } from "react-day-picker";
import "react-day-picker/dist/style.css";
import { format, isSameDay, startOfToday } from "date-fns";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Loader2, Trash2, Plus, Calendar as CalendarIcon, Clock } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { useToast } from "@/hooks/use-toast";
import type { InsertPersonalEvent } from "@shared/routes";
import clsx from "clsx";

export default function CalendarPage() {
  const { isAuthenticated, isLoading: authLoading } = useAuth();
  const [selectedDate, setSelectedDate] = useState<Date | undefined>(startOfToday());
  const [isAddEventOpen, setIsAddEventOpen] = useState(false);

  const { data: bookings } = useBookings();
  const { data: personalEvents } = usePersonalEvents();

  if (authLoading) return <div className="p-10 text-center">Loading...</div>;
  if (!isAuthenticated) return <div className="p-10 text-center">Please log in to view calendar</div>;

  const allEvents = [
    ...(bookings || []).map((b: any) => ({
      id: b.id,
      title: b.event.title,
      date: new Date(b.event.startTime),
      type: "booking" as const,
      data: b
    })),
    ...(personalEvents || []).map((e: any) => ({
      id: e.id,
      title: e.title,
      date: new Date(e.startTime),
      type: "personal" as const,
      data: e
    }))
  ];

  const selectedDayEvents = allEvents.filter(e => 
    selectedDate && isSameDay(e.date, selectedDate)
  );

  const modifiers = {
    hasEvent: (date: Date) => allEvents.some(e => isSameDay(e.date, date)),
  };

  const modifiersStyles = {
    hasEvent: { 
      border: '2px solid var(--primary)',
      fontWeight: 'bold',
      color: 'var(--primary)'
    }
  };

  return (
    <div className="min-h-screen bg-background pt-8 pb-20">
      <div className="container mx-auto px-4">
        <h1 className="font-display font-bold text-3xl mb-8">My Schedule</h1>

        <div className="grid lg:grid-cols-12 gap-8">
          {/* Calendar View */}
          <div className="lg:col-span-8">
            <Card className="h-full border-border/60 shadow-lg overflow-hidden">
              <div className="p-6 flex justify-center w-full">
                <DayPicker
                  mode="single"
                  selected={selectedDate}
                  onSelect={setSelectedDate}
                  modifiers={modifiers}
                  modifiersStyles={modifiersStyles}
                  className="bg-card !font-sans"
                  classNames={{
                    day_selected: "bg-primary text-primary-foreground hover:bg-primary hover:text-primary-foreground focus:bg-primary focus:text-primary-foreground",
                    day_today: "bg-accent/20 text-accent font-bold",
                  }}
                />
              </div>
            </Card>
          </div>

          {/* Events for Selected Day */}
          <div className="lg:col-span-4 space-y-6">
            <div className="flex items-center justify-between">
              <h2 className="font-semibold text-lg">
                {selectedDate ? format(selectedDate, "MMMM do, yyyy") : "Select a date"}
              </h2>
              <Button size="sm" onClick={() => setIsAddEventOpen(true)} className="gap-2">
                <Plus className="w-4 h-4" /> Add Note
              </Button>
            </div>

            <div className="space-y-4 max-h-[600px] overflow-y-auto pr-2">
              {selectedDayEvents.length === 0 ? (
                <div className="text-center py-10 bg-muted/30 rounded-xl border border-dashed border-border">
                  <CalendarIcon className="w-10 h-10 mx-auto text-muted-foreground/50 mb-3" />
                  <p className="text-muted-foreground">No events for this day</p>
                </div>
              ) : (
                selectedDayEvents.map((item) => (
                  <EventListItem key={`${item.type}-${item.id}`} item={item} />
                ))
              )}
            </div>
          </div>
        </div>
      </div>

      <AddPersonalEventDialog 
        isOpen={isAddEventOpen} 
        onClose={() => setIsAddEventOpen(false)} 
        defaultDate={selectedDate}
      />
    </div>
  );
}

function EventListItem({ item }: { item: any }) {
  const { mutate: deleteEvent } = useDeletePersonalEvent();
  
  return (
    <MotionWrapper>
      <div className={clsx(
        "p-4 rounded-xl border transition-all hover:shadow-md",
        item.type === "booking" 
          ? "bg-primary/5 border-primary/20" 
          : "bg-card border-border"
      )}>
        <div className="flex justify-between items-start mb-2">
          <Badge variant={item.type === "booking" ? "default" : "secondary"} className="mb-2">
            {item.type === "booking" ? "Event Booking" : "Personal Note"}
          </Badge>
          {item.type === "personal" && (
            <Button 
              variant="ghost" 
              size="icon" 
              className="h-6 w-6 text-muted-foreground hover:text-destructive"
              onClick={() => deleteEvent(item.id)}
            >
              <Trash2 className="w-3 h-3" />
            </Button>
          )}
        </div>
        
        <h3 className="font-bold text-lg leading-tight mb-1">{item.title}</h3>
        
        <div className="flex items-center text-sm text-muted-foreground gap-3 mt-3">
          <span className="flex items-center gap-1">
            <Clock className="w-3 h-3" />
            {format(item.date, "h:mm a")}
          </span>
        </div>
      </div>
    </MotionWrapper>
  );
}

function MotionWrapper({ children }: { children: React.ReactNode }) {
  // Simple wrapper since full motion setup might be verbose
  return <div className="transition-all duration-300">{children}</div>;
}

function AddPersonalEventDialog({ isOpen, onClose, defaultDate }: { isOpen: boolean, onClose: () => void, defaultDate?: Date }) {
  const { mutate, isPending } = useCreatePersonalEvent();
  const { toast } = useToast();
  const { user } = useAuth();
  
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [time, setTime] = useState("09:00");

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!defaultDate || !user) return;

    const [hours, minutes] = time.split(":").map(Number);
    const start = new Date(defaultDate);
    start.setHours(hours, minutes);
    
    const end = new Date(start);
    end.setHours(hours + 1); // Default 1 hour duration

    const payload: InsertPersonalEvent = {
      title,
      description,
      startTime: start,
      endTime: end,
    };

    mutate(payload, {
      onSuccess: () => {
        toast({ title: "Event added" });
        setTitle("");
        setDescription("");
        onClose();
      },
      onError: () => {
        toast({ title: "Failed to add event", variant: "destructive" });
      }
    });
  };

  return (
    <Dialog open={isOpen} onOpenChange={onClose}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Add Personal Event</DialogTitle>
        </DialogHeader>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="space-y-2">
            <Label>Title</Label>
            <Input required value={title} onChange={e => setTitle(e.target.value)} placeholder="e.g. Gym Session" />
          </div>
          <div className="space-y-2">
            <Label>Time</Label>
            <Input type="time" required value={time} onChange={e => setTime(e.target.value)} />
          </div>
          <div className="space-y-2">
            <Label>Description</Label>
            <Textarea value={description} onChange={e => setDescription(e.target.value)} placeholder="Details..." />
          </div>
          <DialogFooter>
            <Button type="button" variant="ghost" onClick={onClose}>Cancel</Button>
            <Button type="submit" disabled={isPending}>
              {isPending && <Loader2 className="w-4 h-4 mr-2 animate-spin" />}
              Save
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
