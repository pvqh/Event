import { useState } from "react";
import { useAuth } from "@/hooks/use-auth";
import { useCreateBooking } from "@/hooks/use-events";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Loader2, CalendarCheck } from "lucide-react";
import { useToast } from "@/hooks/use-toast";
import { format } from "date-fns";
import type { Event } from "@shared/schema";

interface BookingDialogProps {
  event: Event;
  isOpen: boolean;
  onClose: () => void;
}

export function BookingDialog({ event, isOpen, onClose }: BookingDialogProps) {
  const { user, isAuthenticated } = useAuth();
  const { mutate: bookEvent, isPending } = useCreateBooking();
  const { toast } = useToast();
  
  const handleBooking = () => {
    if (!isAuthenticated) {
      window.location.href = "/api/login";
      return;
    }

    bookEvent({ eventId: event.id }, {
      onSuccess: () => {
        toast({
          title: "Booking Confirmed!",
          description: `You are going to ${event.title}.`,
        });
        onClose();
      },
      onError: (err) => {
        toast({
          title: "Booking Failed",
          description: err.message,
          variant: "destructive",
        });
      }
    });
  };

  return (
    <Dialog open={isOpen} onOpenChange={onClose}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <div className="mx-auto bg-primary/10 w-12 h-12 rounded-full flex items-center justify-center mb-4">
            <CalendarCheck className="w-6 h-6 text-primary" />
          </div>
          <DialogTitle className="text-center text-xl">Confirm Booking</DialogTitle>
          <DialogDescription className="text-center pt-2">
            You are about to book a ticket for <br />
            <span className="font-semibold text-foreground">{event.title}</span>
          </DialogDescription>
        </DialogHeader>
        
        <div className="bg-muted/50 rounded-lg p-4 my-2 text-sm space-y-2">
          <div className="flex justify-between">
            <span className="text-muted-foreground">Date</span>
            <span className="font-medium">{format(new Date(event.startTime), "PPP")}</span>
          </div>
          <div className="flex justify-between">
            <span className="text-muted-foreground">Time</span>
            <span className="font-medium">{format(new Date(event.startTime), "p")}</span>
          </div>
          <div className="flex justify-between">
            <span className="text-muted-foreground">Location</span>
            <span className="font-medium text-right truncate ml-4">{event.location}</span>
          </div>
          <div className="border-t border-border/50 my-2 pt-2 flex justify-between">
            <span className="font-semibold">Total Price</span>
            <span className="font-bold text-primary">{event.price === 0 ? "Free" : `$${event.price}`}</span>
          </div>
        </div>

        <DialogFooter className="sm:justify-center gap-2">
          <Button variant="outline" onClick={onClose} disabled={isPending} className="w-full sm:w-auto">
            Cancel
          </Button>
          <Button onClick={handleBooking} disabled={isPending} className="w-full sm:w-auto min-w-[120px]">
            {isPending ? (
              <>
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                Processing
              </>
            ) : (
              "Confirm Booking"
            )}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
