import { useState } from "react";
import { useAuth } from "@/hooks/use-auth";
import { useCreateEvent } from "@/hooks/use-events";
import { useToast } from "@/hooks/use-toast";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Loader2, Calendar, MapPin, Tag, Clock, DollarSign, Users, Image, ArrowLeft } from "lucide-react";
import { Link, useLocation } from "wouter";
import { UserPlus } from "lucide-react";
import { motion } from "framer-motion";

const CATEGORIES = [
  "Music", "Concert", "Workshop", "Tech", "Business",
  "Art", "Sports", "Food", "Party", "Meetup", "Other",
];

const DURATION_OPTIONS = [
  { label: "1 hour", hours: 1 },
  { label: "2 hours", hours: 2 },
  { label: "3 hours", hours: 3 },
  { label: "4 hours", hours: 4 },
  { label: "6 hours", hours: 6 },
  { label: "8 hours (full day)", hours: 8 },
  { label: "24 hours (all day)", hours: 24 },
  { label: "48 hours (2 days)", hours: 48 },
];

export default function CreateEvent() {
  const { isAuthenticated, isLoading: authLoading } = useAuth();
  const { mutate, isPending } = useCreateEvent();
  const { toast } = useToast();
  const [, setLocation] = useLocation();

  const [formData, setFormData] = useState({
    title: "",
    description: "",
    location: "",
    category: "",
    price: "0",
    date: "",
    time: "18:00",
    durationHours: "2",
    imageUrl: "",
    capacity: "100",
  });

  if (authLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <Loader2 className="animate-spin w-8 h-8 text-primary" />
      </div>
    );
  }

  if (!isAuthenticated) {
    return (
      <div className="min-h-screen bg-background flex flex-col items-center justify-center gap-4 px-4">
        <div className="w-16 h-16 rounded-2xl bg-primary/10 flex items-center justify-center mb-2">
          <UserPlus className="w-8 h-8 text-primary" />
        </div>
        <h2 className="font-display font-bold text-2xl">Create an Account to Host Events</h2>
        <p className="text-muted-foreground text-center max-w-sm">
          Sign up for free to publish your own events and reach thousands of people.
        </p>
        <div className="flex gap-3">
          <Link href="/auth">
            <Button size="lg" data-testid="button-goto-register">
              Sign Up Free
            </Button>
          </Link>
          <Link href="/auth">
            <Button size="lg" variant="outline" data-testid="button-goto-login">
              Log In
            </Button>
          </Link>
        </div>
      </div>
    );
  }

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();

    if (!formData.category) {
      toast({ title: "Please select a category", variant: "destructive" });
      return;
    }

    const startDateTime = new Date(`${formData.date}T${formData.time}`);
    if (isNaN(startDateTime.getTime())) {
      toast({ title: "Invalid date or time", variant: "destructive" });
      return;
    }

    const durationMs = parseFloat(formData.durationHours) * 60 * 60 * 1000;
    const endDateTime = new Date(startDateTime.getTime() + durationMs);

    const payload = {
      title: formData.title,
      description: formData.description,
      location: formData.location,
      category: formData.category,
      price: parseInt(formData.price) || 0,
      imageUrl: formData.imageUrl || null,
      startTime: startDateTime.toISOString(),
      endTime: endDateTime.toISOString(),
      capacity: parseInt(formData.capacity) || 100,
    };

    mutate(payload as any, {
      onSuccess: (event) => {
        toast({
          title: "Event published! 🎉",
          description: `"${event.title}" is now live and will appear in recommendations.`,
        });
        setLocation("/");
      },
      onError: (error) => {
        toast({ title: "Failed to create event", description: error.message, variant: "destructive" });
      }
    });
  };

  const handleChange = (key: string, value: string) => {
    setFormData(prev => ({ ...prev, [key]: value }));
  };

  return (
    <div className="min-h-screen bg-background py-10 pb-20">
      <div className="container mx-auto px-4 max-w-2xl">
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
        >
          <div className="flex items-center gap-3 mb-8">
            <Link href="/">
              <Button variant="ghost" size="icon" className="rounded-full">
                <ArrowLeft className="w-5 h-5" />
              </Button>
            </Link>
            <div>
              <h1 className="font-display font-bold text-3xl">Create an Event</h1>
              <p className="text-muted-foreground text-sm mt-0.5">Fill in the details to publish your event</p>
            </div>
          </div>

          <Card className="border-border shadow-xl rounded-2xl overflow-hidden">
            <CardContent className="pt-6">
              <form onSubmit={handleSubmit} className="space-y-6">

                {/* Title */}
                <div className="space-y-2">
                  <Label className="font-semibold flex items-center gap-2">
                    <Tag className="w-4 h-4 text-primary" />
                    Event Title
                  </Label>
                  <Input
                    required
                    data-testid="input-event-title"
                    value={formData.title}
                    onChange={e => handleChange("title", e.target.value)}
                    placeholder="e.g. Neon Night Electronic Party"
                    className="h-11"
                  />
                </div>

                {/* Category + Price */}
                <div className="grid grid-cols-2 gap-4">
                  <div className="space-y-2">
                    <Label className="font-semibold flex items-center gap-2">
                      <Tag className="w-4 h-4 text-primary" />
                      Category
                    </Label>
                    <Select onValueChange={val => handleChange("category", val)}>
                      <SelectTrigger data-testid="select-category" className="h-11">
                        <SelectValue placeholder="Choose..." />
                      </SelectTrigger>
                      <SelectContent>
                        {CATEGORIES.map(cat => (
                          <SelectItem key={cat} value={cat}>{cat}</SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </div>
                  <div className="space-y-2">
                    <Label className="font-semibold flex items-center gap-2">
                      <DollarSign className="w-4 h-4 text-primary" />
                      Price ($)
                    </Label>
                    <Input
                      type="number"
                      min="0"
                      data-testid="input-price"
                      value={formData.price}
                      onChange={e => handleChange("price", e.target.value)}
                      placeholder="0 for free"
                      className="h-11"
                    />
                  </div>
                </div>

                {/* Date + Time */}
                <div className="grid grid-cols-2 gap-4">
                  <div className="space-y-2">
                    <Label className="font-semibold flex items-center gap-2">
                      <Calendar className="w-4 h-4 text-primary" />
                      Date
                    </Label>
                    <Input
                      type="date"
                      required
                      data-testid="input-date"
                      value={formData.date}
                      onChange={e => handleChange("date", e.target.value)}
                      min={new Date().toISOString().split("T")[0]}
                      className="h-11"
                    />
                  </div>
                  <div className="space-y-2">
                    <Label className="font-semibold flex items-center gap-2">
                      <Clock className="w-4 h-4 text-primary" />
                      Start Time
                    </Label>
                    <Input
                      type="time"
                      required
                      data-testid="input-time"
                      value={formData.time}
                      onChange={e => handleChange("time", e.target.value)}
                      className="h-11"
                    />
                  </div>
                </div>

                {/* Duration */}
                <div className="space-y-2">
                  <Label className="font-semibold flex items-center gap-2">
                    <Clock className="w-4 h-4 text-primary" />
                    Duration
                  </Label>
                  <Select value={formData.durationHours} onValueChange={val => handleChange("durationHours", val)}>
                    <SelectTrigger data-testid="select-duration" className="h-11">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      {DURATION_OPTIONS.map(opt => (
                        <SelectItem key={opt.hours} value={String(opt.hours)}>{opt.label}</SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>

                {/* Location */}
                <div className="space-y-2">
                  <Label className="font-semibold flex items-center gap-2">
                    <MapPin className="w-4 h-4 text-primary" />
                    Location
                  </Label>
                  <Input
                    required
                    data-testid="input-location"
                    value={formData.location}
                    onChange={e => handleChange("location", e.target.value)}
                    placeholder="Venue name or address"
                    className="h-11"
                  />
                </div>

                {/* Capacity */}
                <div className="space-y-2">
                  <Label className="font-semibold flex items-center gap-2">
                    <Users className="w-4 h-4 text-primary" />
                    Capacity
                  </Label>
                  <Input
                    type="number"
                    min="1"
                    data-testid="input-capacity"
                    value={formData.capacity}
                    onChange={e => handleChange("capacity", e.target.value)}
                    placeholder="Max attendees"
                    className="h-11"
                  />
                </div>

                {/* Image URL */}
                <div className="space-y-2">
                  <Label className="font-semibold flex items-center gap-2">
                    <Image className="w-4 h-4 text-primary" />
                    Cover Image URL
                    <span className="text-xs font-normal text-muted-foreground">(optional)</span>
                  </Label>
                  <Input
                    data-testid="input-image-url"
                    value={formData.imageUrl}
                    onChange={e => handleChange("imageUrl", e.target.value)}
                    placeholder="https://images.unsplash.com/photo-..."
                    className="h-11"
                  />
                  {formData.imageUrl && (
                    <div className="mt-2 rounded-xl overflow-hidden h-32 bg-muted">
                      <img
                        src={formData.imageUrl}
                        alt="Preview"
                        className="w-full h-full object-cover"
                        onError={e => (e.currentTarget.style.display = "none")}
                      />
                    </div>
                  )}
                  <p className="text-xs text-muted-foreground">
                    Tip: Use a photo URL from{" "}
                    <a href="https://unsplash.com" target="_blank" rel="noopener noreferrer" className="text-primary underline">
                      Unsplash
                    </a>{" "}
                    for best results.
                  </p>
                </div>

                {/* Description */}
                <div className="space-y-2">
                  <Label className="font-semibold">Description</Label>
                  <Textarea
                    required
                    data-testid="input-description"
                    value={formData.description}
                    onChange={e => handleChange("description", e.target.value)}
                    className="min-h-[140px] resize-none"
                    placeholder="Tell people what makes your event special. Be specific — this helps our AI recommend it to the right people!"
                  />
                </div>

                {/* Actions */}
                <div className="pt-2 flex flex-col sm:flex-row justify-end gap-3">
                  <Link href="/">
                    <Button type="button" variant="outline" className="w-full sm:w-auto">
                      Cancel
                    </Button>
                  </Link>
                  <Button
                    type="submit"
                    data-testid="button-publish"
                    disabled={isPending}
                    className="w-full sm:w-auto min-w-[140px] shadow-lg shadow-primary/20"
                  >
                    {isPending ? (
                      <>
                        <Loader2 className="animate-spin w-4 h-4 mr-2" />
                        Publishing...
                      </>
                    ) : (
                      "Publish Event 🚀"
                    )}
                  </Button>
                </div>
              </form>
            </CardContent>
          </Card>
        </motion.div>
      </div>
    </div>
  );
}
