export function Login3DBackground() {
  return (
    <div
      className="pointer-events-none fixed inset-0 z-0 overflow-hidden select-none perspective-1200 preserve-3d"
      aria-hidden="true"
    >
      {/* ── Ambient Glowing Light Sources ──────────────────────── */}
      <div className="absolute -top-32 left-1/2 -translate-x-1/2 h-96 w-[700px] rounded-full bg-gradient-to-b from-primary/20 via-purple-500/10 to-transparent blur-3xl animate-pulse" />
      <div className="absolute top-1/4 -left-32 h-80 w-80 rounded-full bg-indigo-500/12 blur-[100px]" />
      <div className="absolute top-1/3 -right-32 h-80 w-80 rounded-full bg-cyan-500/10 blur-[100px]" />
      <div className="absolute -bottom-32 left-1/3 h-96 w-96 rounded-full bg-purple-600/12 blur-[120px]" />

      {/* ── 3D Horizon Ground Grid (Isometric Perspective) ──────── */}
      <div
        className="absolute inset-x-0 bottom-0 h-[55vh] w-full bg-3d-grid opacity-25 dark:opacity-35 animate-grid-pulse origin-bottom"
        style={{
          transform: 'perspective(450px) rotateX(68deg) translateY(22%) scale(2.2)',
          maskImage: 'radial-gradient(ellipse at 50% 30%, black 20%, transparent 75%)',
          WebkitMaskImage: 'radial-gradient(ellipse at 50% 30%, black 20%, transparent 75%)',
        }}
      />

      {/* ── Floating 3D Geometric Depth Accents ──────────────────── */}
      {/* Top-left: 3D perspective rotating ring */}
      <div
        className="hidden md:block absolute top-[8%] left-[6%] animate-float-slow"
        style={{
          transform: 'perspective(800px) rotateX(55deg) rotateZ(-15deg)',
        }}
      >
        <div className="h-36 w-36 lg:h-48 lg:w-48 rounded-full border-2 border-primary/20 dark:border-primary/30" />
        <div className="absolute inset-3 rounded-full border border-primary/10 dark:border-primary/15" />
      </div>

      {/* Top-right: Concentric circles */}
      <div
        className="hidden md:block absolute top-[6%] right-[8%] animate-float-reverse"
        style={{
          transform: 'perspective(600px) rotateX(40deg) rotateZ(20deg)',
        }}
      >
        <div className="h-28 w-28 lg:h-36 lg:w-36 rounded-full border border-indigo-400/15 dark:border-indigo-400/25 flex items-center justify-center">
          <div className="h-16 w-16 lg:h-20 lg:w-20 rounded-full border border-indigo-400/20 dark:border-indigo-400/30 flex items-center justify-center">
            <div className="h-6 w-6 lg:h-8 lg:w-8 rounded-full bg-indigo-500/10 dark:bg-indigo-500/15" />
          </div>
        </div>
      </div>

      {/* Bottom-left: Floating dotted tech arc */}
      <div
        className="hidden xl:block absolute bottom-[10%] left-[8%] animate-float-slow"
        style={{
          transform: 'perspective(600px) rotateX(30deg) rotateZ(-10deg)',
        }}
      >
        <svg width="120" height="120" viewBox="0 0 140 140" fill="none" className="text-primary/20 dark:text-primary/30">
          <circle cx="70" cy="70" r="60" stroke="currentColor" strokeWidth="1.5" strokeDasharray="6 8" />
          <circle cx="70" cy="70" r="40" stroke="currentColor" strokeWidth="1" strokeDasharray="4 6" />
          <circle cx="70" cy="70" r="4" fill="currentColor" fillOpacity="0.4" />
        </svg>
      </div>

      {/* Bottom-right: Stacked 3D semi-transparent planes */}
      <div
        className="hidden xl:block absolute bottom-[8%] right-[8%] animate-float-reverse"
        style={{
          transform: 'perspective(800px) rotateX(50deg) rotateZ(15deg)',
          transformStyle: 'preserve-3d',
        }}
      >
        <div className="h-20 w-32 lg:h-24 lg:w-40 rounded-xl bg-primary/[0.04] dark:bg-primary/[0.07] border border-primary/15 dark:border-primary/20 backdrop-blur-sm" />
        <div
          className="absolute top-0 left-0 h-20 w-32 lg:h-24 lg:w-40 rounded-xl bg-indigo-500/[0.03] dark:bg-indigo-500/[0.06] border border-indigo-400/12 dark:border-indigo-400/18"
          style={{ transform: 'translateZ(14px) translateX(8px) translateY(-8px)' }}
        />
      </div>

      {/* Center-top: Reticle */}
      <div
        className="hidden sm:block absolute top-[14%] left-1/2 -translate-x-1/2 opacity-60"
        style={{
          transform: 'perspective(500px) rotateX(60deg) translateX(-50%)',
        }}
      >
        <svg width="70" height="70" viewBox="0 0 80 80" fill="none" className="text-foreground/[0.05] dark:text-foreground/[0.08]">
          <line x1="40" y1="0" x2="40" y2="80" stroke="currentColor" strokeWidth="0.5" />
          <line x1="0" y1="40" x2="80" y2="40" stroke="currentColor" strokeWidth="0.5" />
          <circle cx="40" cy="40" r="20" stroke="currentColor" strokeWidth="0.5" />
        </svg>
      </div>

      {/* Scattered ambient glowing nodes */}
      <div className="absolute top-[20%] left-[22%] h-2 w-2 rounded-full bg-emerald-500/20 dark:bg-emerald-500/30 animate-pulse" />
      <div className="absolute top-[18%] right-[24%] h-1.5 w-1.5 rounded-full bg-primary/20 dark:bg-primary/30" />
      <div className="absolute bottom-[24%] left-[16%] h-1.5 w-1.5 rounded-full bg-cyan-500/20 dark:bg-cyan-500/30" />
      <div className="absolute bottom-[18%] right-[22%] h-2 w-2 rounded-full bg-indigo-500/20 dark:bg-indigo-500/30 animate-pulse" />
    </div>
  )
}
