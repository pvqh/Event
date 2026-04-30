import { Link, useLocation } from "wouter";
import { useAuth } from "@/hooks/use-auth";
import { Button } from "@/components/ui/button";
import { Calendar, User, LogOut, Plus, Search, FlaskConical } from "lucide-react";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";

export function Navbar() {
  const [location] = useLocation();
  const { user, logout, isAuthenticated } = useAuth();

  const isActive = (path: string) => location === path;

  return (
    <nav className="sticky top-0 z-50 w-full border-b bg-background/80 backdrop-blur-xl supports-[backdrop-filter]:bg-background/60">
      <div className="container mx-auto px-4 h-16 flex items-center justify-between">
        <div className="flex items-center gap-8">
          <Link href="/" className="flex items-center gap-2 group">
            <div className="w-8 h-8 rounded-lg bg-primary flex items-center justify-center transform group-hover:rotate-12 transition-transform">
              <span className="text-primary-foreground font-bold text-lg">S</span>
            </div>
            <span className="font-display font-bold text-xl tracking-tight">Sick Events</span>
          </Link>

          <div className="hidden md:flex items-center gap-6">
            <Link href="/" className={`text-sm font-medium transition-colors hover:text-primary ${isActive("/") ? "text-primary" : "text-muted-foreground"}`}>
              Discover
            </Link>
            {isAuthenticated && (
              <Link href="/calendar" className={`text-sm font-medium transition-colors hover:text-primary ${isActive("/calendar") ? "text-primary" : "text-muted-foreground"}`}>
                Calendar
              </Link>
            )}
            <Link href="/evaluation" className={`text-sm font-medium transition-colors hover:text-primary flex items-center gap-1.5 ${isActive("/evaluation") ? "text-primary" : "text-muted-foreground"}`} data-testid="link-nav-evaluation">
              <FlaskConical className="w-3.5 h-3.5" />
              Evaluation
            </Link>
          </div>
        </div>

        <div className="flex items-center gap-4">
          {isAuthenticated ? (
            <>
              <Button variant="ghost" size="icon" className="md:hidden">
                <Search className="w-5 h-5" />
              </Button>
              
              <Link href="/create-event">
                <Button variant="outline" size="sm" className="hidden md:flex gap-2 border-primary/20 hover:bg-primary/5 hover:text-primary">
                  <Plus className="w-4 h-4" />
                  Create Event
                </Button>
              </Link>

              <DropdownMenu>
                <DropdownMenuTrigger asChild>
                  <Button variant="ghost" size="icon" className="rounded-full overflow-hidden border border-border">
                    {user?.profileImageUrl ? (
                      <img src={user.profileImageUrl} alt="Avatar" className="w-full h-full object-cover" />
                    ) : (
                      <User className="w-5 h-5 text-muted-foreground" />
                    )}
                  </Button>
                </DropdownMenuTrigger>
                <DropdownMenuContent align="end" className="w-56">
                  <DropdownMenuLabel>
                    <div className="flex flex-col space-y-1">
                      <p className="text-sm font-medium leading-none">{user?.firstName} {user?.lastName}</p>
                      <p className="text-xs leading-none text-muted-foreground">{user?.email}</p>
                    </div>
                  </DropdownMenuLabel>
                  <DropdownMenuSeparator />
                  <DropdownMenuItem asChild>
                    <Link href="/profile" className="cursor-pointer w-full">
                      <User className="mr-2 h-4 w-4" />
                      <span>Profile</span>
                    </Link>
                  </DropdownMenuItem>
                  <DropdownMenuItem asChild>
                    <Link href="/calendar" className="cursor-pointer w-full">
                      <Calendar className="mr-2 h-4 w-4" />
                      <span>My Calendar</span>
                    </Link>
                  </DropdownMenuItem>
                  <DropdownMenuSeparator />
                  <DropdownMenuItem onClick={() => logout()} className="text-destructive focus:text-destructive cursor-pointer">
                    <LogOut className="mr-2 h-4 w-4" />
                    <span>Log out</span>
                  </DropdownMenuItem>
                </DropdownMenuContent>
              </DropdownMenu>
            </>
          ) : (
            <div className="flex items-center gap-2">
              <Link href="/create-event">
                <Button variant="outline" size="sm" className="hidden md:flex gap-2 border-primary/20 hover:bg-primary/5 hover:text-primary" data-testid="button-nav-create-event">
                  <Plus className="w-4 h-4" />
                  Create Event
                </Button>
              </Link>
              <Button variant="ghost" size="sm" data-testid="button-nav-login" onClick={() => window.location.href = "/auth"}>
                Log in
              </Button>
              <Button size="sm" data-testid="button-nav-signup" onClick={() => window.location.href = "/auth"} className="bg-primary hover:bg-primary/90">
                Sign up
              </Button>
            </div>
          )}
        </div>
      </div>
    </nav>
  );
}
