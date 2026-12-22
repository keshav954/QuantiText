/**
 * Minimal TopBar (#15140F ink, 64px height):
 * - Left: 3-line sidebar toggle button + "QuantiText" brand logo
 * - Right: User profile avatar + 3-line menu icon opening Edit Profile & Log Out
 */

import { useState } from 'react'
import { NavLink, useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { LogOut, Menu, User, UserCog } from 'lucide-react'
import { getMe, logout } from '@/api/auth'

interface TopBarProps {
  sidebarOpen: boolean
  onToggleSidebar: () => void
}

export function TopBar({ sidebarOpen, onToggleSidebar }: TopBarProps) {
  const navigate = useNavigate()
  const [showProfileMenu, setShowProfileMenu] = useState(false)

  const { data: user } = useQuery({
    queryKey: ['auth', 'me'],
    queryFn: getMe,
    staleTime: 10 * 60_000,
    retry: false,
  })

  const initials = (user?.full_name || user?.email || '')
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? '')
    .join('')

  return (
    <header className="relative z-30 bg-[#15140F] text-[#F7F4EE] border-b border-[#2C2820] no-print">
      <div className="flex h-16 items-center justify-between px-4 md:px-6">
        {/* Left: 3-line Sidebar toggle + QuantiText wordmark */}
        <div className="flex items-center gap-3">
          <button
            id="sidebar-toggle-btn"
            type="button"
            onClick={onToggleSidebar}
            className="flex h-9 w-9 items-center justify-center rounded-[8px] border border-[#3D382E] bg-[#1E1C16] text-[#F7F4EE] hover:border-[#E8A87C]/70 transition-colors focus-ring"
            aria-label={sidebarOpen ? 'Close navigation menu' : 'Open navigation menu'}
            aria-expanded={sidebarOpen}
            aria-controls="app-sidebar"
            title={sidebarOpen ? 'Close sidebar' : 'Open sidebar'}
          >
            <Menu className="h-4 w-4 text-[#E8A87C]" />
          </button>

          <NavLink
            to="/dashboard"
            className="font-editorial text-xl font-semibold tracking-tight text-[#F7F4EE] shrink-0 focus-ring rounded"
          >
            Quanti<em className="italic font-normal text-[#E8A87C]">Text</em>
          </NavLink>
        </div>

        {/* Right: User profile logo + 3-line dropdown trigger (Edit Profile & Log Out) */}
        <div className="relative">
          <button
            id="profile-menu-btn"
            type="button"
            onClick={() => setShowProfileMenu((open) => !open)}
            className="flex items-center gap-2 rounded-full border border-[#3D382E] bg-[#1E1C16] pl-1.5 pr-3 py-1.5 text-[#F7F4EE] hover:border-[#E8A87C]/70 transition-colors focus-ring"
            aria-expanded={showProfileMenu}
            aria-haspopup="menu"
            aria-label="User profile menu"
          >
            <span className="flex h-7 w-7 items-center justify-center rounded-full bg-[#E8A87C] font-sans text-xs font-bold text-[#15140F]">
              {initials || <User className="h-3.5 w-3.5" />}
            </span>
            <Menu className="h-4 w-4 text-[#B5AEA0]" />
          </button>

          {showProfileMenu && (
            <>
              <div
                className="fixed inset-0 z-40"
                onClick={() => setShowProfileMenu(false)}
              />
              <div
                role="menu"
                className="absolute right-0 top-full z-50 mt-2 w-56 rounded-[14px] border border-border bg-popover p-1.5 text-popover-foreground shadow-2xl"
              >
                {user && (
                  <div className="px-3 py-2 border-b border-border mb-1">
                    <p className="font-serif text-sm font-medium text-foreground truncate">
                      {user.full_name}
                    </p>
                    <p className="font-sans text-[11px] text-muted-foreground truncate">
                      {user.email}
                    </p>
                  </div>
                )}

                <button
                  id="menu-edit-profile-btn"
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setShowProfileMenu(false)
                    navigate('/profile')
                  }}
                  className="flex w-full items-center gap-2.5 rounded-[8px] px-3 py-2 font-sans text-xs text-foreground hover:bg-muted focus-ring"
                >
                  <UserCog className="h-3.5 w-3.5 text-primary" />
                  <span>Edit Profile</span>
                </button>

                <button
                  id="logout-btn"
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setShowProfileMenu(false)
                    logout()
                  }}
                  className="flex w-full items-center gap-2.5 rounded-[8px] px-3 py-2 font-sans text-xs text-critical hover:bg-critical/10 focus-ring"
                >
                  <LogOut className="h-3.5 w-3.5" />
                  <span>Log Out</span>
                </button>
              </div>
            </>
          )}
        </div>
      </div>
    </header>
  )
}
